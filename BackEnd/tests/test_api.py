import os
import tempfile
import unittest
from unittest.mock import patch

_temp = tempfile.TemporaryDirectory()
os.environ['DATABASE_URL'] = 'sqlite:///' + _temp.name + '/test.db'
os.environ['FIRST_SUPERUSER'] = 'reviewer@example.test'
os.environ['SECRET_KEY'] = 'test-only-secret-012345678901234567890123456789'
os.environ['GOOGLE_CLIENT_ID'] = 'test-google-client-id'
os.environ['GOOGLE_CLIENT_SECRET'] = 'test-google-client-secret'
os.environ['GOOGLE_REDIRECT_URI'] = 'http://testserver/api/auth/google/callback'
os.environ['FRONTEND_URL'] = 'http://localhost:5173'
from fastapi.testclient import TestClient
from sqlmodel import SQLModel, Session, select
from app.main import app
from app.db import engine
from app.auth import ensure_default_admin, issue_oauth_state, issue_token
from app.models import Proposal, User, OPD, KategoriBelanja
from fixtures import seed_proposals

class WorkflowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        SQLModel.metadata.create_all(engine)
        cls.client = TestClient(app)
        with Session(engine) as db:
            ensure_default_admin(db)
            admin_user = db.exec(select(User).where(User.email == 'reviewer@example.test')).first()
            cls.token = issue_token(admin_user)
            seed_proposals(db)
            if not db.exec(select(OPD)).first():
                db.add(OPD(nama_opd='Dinas PUPR', kode_opd='1.03'))
                db.add(KategoriBelanja(kategori='Belanja Modal', kelompok='MODAL'))
                db.commit()
        cls.headers = {'Authorization': 'Bearer ' + cls.token}

    def get(self,path): return self.client.get('/api'+path,headers=self.headers)

    def test_01_authentication(self):
        self.assertEqual(self.client.get('/api/proposals').status_code, 401)
        self.assertEqual(self.client.get('/api/proposals', headers={'Authorization': 'Bearer malformed'}).status_code, 401)
        r_login = self.client.get('/api/auth/google/login', follow_redirects=False)
        self.assertEqual(r_login.status_code, 302)
        self.assertIn('accounts.google.com/o/oauth2/v2/auth', r_login.headers['location'])

        state = issue_oauth_state()
        with patch('app.main.exchange_google_code', return_value={'email': 'unregistered@example.test', 'email_verified': True, 'name': 'Stranger'}):
            r_unreg = self.client.get(f'/api/auth/google/callback?code=abc&state={state}', follow_redirects=False)
            self.assertEqual(r_unreg.status_code, 302)
            self.assertIn('auth_error=', r_unreg.headers['location'])

        state2 = issue_oauth_state()
        with patch('app.main.exchange_google_code', return_value={'email': 'reviewer@example.test', 'email_verified': True, 'name': 'Admin Utama'}):
            r_ok = self.client.get(f'/api/auth/google/callback?code=abc&state={state2}', follow_redirects=False)
            self.assertEqual(r_ok.status_code, 302)
            self.assertIn('#token=', r_ok.headers['location'])

        me = self.get('/me').json()
        self.assertEqual(me['role'], 'admin')
        self.assertTrue(me['is_admin'])

    def test_02_dashboard(self):
        d=self.get('/dashboard?year=2027').json()
        self.assertEqual(d['total'],5)
        self.assertEqual(d['missing_opd'],2)
        self.assertEqual(d['categories'],{'Fisik':3,'Non Fisik':1,'Hibah':1})
        self.assertEqual(d['reviewed'],0)
        self.assertEqual(len(d['districts']),2)
        self.assertEqual(d['villages'],2)

    def test_03_filters_pagination_and_isolation(self):
        r=self.get('/proposals?year=2027&district=Tegal%20Selatan&size=10').json()
        self.assertEqual(r['total'],2)
        self.assertEqual(len(r['items']),2)
        self.assertEqual(self.get('/proposals?year=2027&missing_opd=true').json()['total'],2)
        self.assertEqual(self.get('/proposals?year=2028').json()['total'],0)
        self.assertEqual(self.get('/proposals?year=2027&q=%25').json()['total'],0)
        self.assertEqual(self.get('/proposals?page=0').status_code,422)
        self.assertEqual(self.get('/proposals/999999').status_code,404)

    def review_body(self):
        detail=self.get('/proposals/1').json()
        p=detail['proposal']
        return {k:p[k] for k in ['version','opd','category','completeness','feasibility','decision','notes','evidence','scores','cost','beneficiaries']} | {'reason':'Verifikasi lapangan selesai', 'criteria_version': detail['criteria']['version']}

    def patch(self,body): return self.client.patch('/api/proposals/1',headers=self.headers,json=body)

    def test_04_review_validation_scoring_audit_conflicts(self):
        body=self.review_body()
        body['decision']='Direkomendasikan'
        self.assertEqual(self.patch(body).status_code,422)
        body.update(decision='Belum dibahas',scores={'urgency':5})
        self.assertEqual(self.patch(body).status_code,422)
        body['evidence']='Hasil survei jalan, daftar penerima manfaat, dan dokumen rencana.'
        r=self.patch(body)
        self.assertEqual(r.status_code,200,r.text)
        self.assertIsNone(r.json()['proposal']['score'])
        self.assertEqual(self.patch(body).status_code,409)
        body=self.review_body()
        body.update(completeness='Lengkap',feasibility='Layak',decision='Direkomendasikan',scores={
            'urgency':5,'benefit':4,'equity':3,'alignment':2,'sustainability':1})
        r=self.patch(body)
        self.assertEqual(r.status_code,200,r.text)
        self.assertEqual(r.json()['proposal']['score'],70)
        history=self.get('/proposals/1').json()['history']
        self.assertEqual(len(history),2)
        self.assertEqual(history[0]['actor'],'reviewer@example.test')
        self.assertEqual(history[0]['changes']['decision']['after'],'Direkomendasikan')
        self.assertEqual(self.get('/proposals/1').json()['proposal']['decision'],'Direkomendasikan')
        body=self.review_body();body['scores']['urgency']=6
        self.assertEqual(self.patch(body).status_code,422)
        body=self.review_body();body['reason']='     '
        self.assertEqual(self.patch(body).status_code,422)
        self.assertEqual(self.get('/proposals?sort=score').json()['items'][0]['id'],1)

    def test_05_duplicate_candidates_not_auto_merged(self):
        p=self.get('/proposals?q=3099184').json()['items'][0]
        candidates=self.get('/proposals/'+str(p['id'])).json()['candidates']
        self.assertEqual(candidates[0]['source_id'],'3107784')
        self.assertEqual(self.get('/dashboard').json()['total'],5)

    def test_06_no_file_endpoint_or_raw_payload(self):
        self.assertNotIn('/api/import', self.client.get('/openapi.json').json()['paths'])
        self.assertEqual(self.client.post('/api/import', headers=self.headers).status_code,404)
        self.assertNotIn('source', self.get('/proposals/1').json()['proposal'])

    def test_07_export_and_formula_safety(self):
        r=self.get('/proposals/export?category=Hibah')
        self.assertEqual(r.status_code,200)
        self.assertIn('text/csv',r.headers['content-type'])
        with Session(engine) as db:
            p=db.get(Proposal,1);p.notes='=1+1';db.add(p);db.commit()
        self.assertIn("'=1+1",self.get('/proposals/export?q=2981451').text)

    def test_08_settings_validation_and_admin_access(self):
        import copy
        from app.auth import current_user
        config = self.get('/settings/criteria?year=2027').json()['config']
        self.assertEqual(len(config['items']),5)
        body = {'version':config['version'], 'items':config['items'], 'reason':'Penyesuaian bobot uji'}
        def save(data):
            return self.client.patch('/api/settings/criteria?year=2027',headers=self.headers,json=data)
        invalid=copy.deepcopy(body);invalid['items'][0]['weight']='29'
        self.assertEqual(save(invalid).status_code,422)
        invalid=copy.deepcopy(body);invalid['items'][0]['weight']='-1'
        self.assertEqual(save(invalid).status_code,422)
        invalid=copy.deepcopy(body);invalid['items'][0]['weight']='30.001'
        self.assertEqual(save(invalid).status_code,422)
        invalid=copy.deepcopy(body);invalid['items'][0]['name']='   '
        self.assertEqual(save(invalid).status_code,422)
        invalid=copy.deepcopy(body);invalid['items'][0]['name']=invalid['items'][1]['name']
        self.assertEqual(save(invalid).status_code,422)
        invalid=copy.deepcopy(body);invalid['items'][0]['key']=invalid['items'][1]['key']
        self.assertEqual(save(invalid).status_code,422)
        invalid=copy.deepcopy(body);invalid['items'][0]['key']='replacement'
        self.assertEqual(save(invalid).status_code,422)
        self.assertEqual(self.client.patch('/api/settings/criteria',json=body).status_code,401)
        app.dependency_overrides[current_user]=lambda: User(email='other@example.test', role='bidang')
        try:
            self.assertEqual(save(body).status_code,403)
            self.assertFalse(self.get('/settings/criteria').json()['can_edit'])
        finally:
            app.dependency_overrides.clear()
        self.assertEqual(self.get('/settings/criteria').json()['config']['version'],config['version'])

    def test_09_reweight_add_and_stale_review(self):
        import copy
        settings=self.get('/settings/criteria').json()['config']
        old_review=self.review_body()
        body={'version':settings['version'], 'items':copy.deepcopy(settings['items']), 'reason':'Bobot diperbarui untuk pengujian'}
        body['items'][0].update(name='Urgensi kondisi',weight='20')
        body['items'][1]['weight']='35'
        def save(data):
            return self.client.patch('/api/settings/criteria?year=2027',headers=self.headers,json=data)
        r=save(body)
        self.assertEqual(r.status_code,200,r.text)
        self.assertEqual(self.get('/proposals/1').json()['proposal']['score'],68)
        self.assertEqual(save(body).status_code,409)
        self.assertEqual(self.patch(old_review).status_code,409)
        self.assertEqual(self.get('/settings/criteria?year=2028').json()['config']['items'][0]['weight'],'30')
        self.assertEqual(self.get('/proposals?sort=score').json()['items'][0]['score'],68)
        self.assertIn('68.0',self.get('/proposals/export?q=2981451').text)
        body['version']=r.json()['config']['version']
        body['items'][0]['weight']='10'
        body['items'].append({'key':'readiness','name':'Kesiapan pelaksanaan','description':'Bukti kesiapan lokasi','weight':'10'})
        r=save(body)
        self.assertEqual(r.status_code,200,r.text)
        self.assertEqual(r.json()['reset_recommendations'],1)
        detail=self.get('/proposals/1').json()
        self.assertIsNone(detail['proposal']['score'])
        self.assertEqual(detail['proposal']['decision'],'Belum dibahas')
        self.assertEqual(detail['proposal']['scores']['urgency'],5)
        self.assertEqual(len(detail['criteria']['items']),6)
        self.assertEqual(detail['history'][0]['action'],'Kriteria penilaian diperbarui')
        review=self.review_body();review['scores']['readiness']=4
        self.assertEqual(self.patch(review).json()['proposal']['score'],66)
        review=self.review_body();review['scores']['unknown']=1
        self.assertEqual(self.patch(review).status_code,422)
        review=self.review_body();review['scores']['readiness']=2.5
        self.assertEqual(self.patch(review).status_code,422)
        self.assertEqual(len(self.get('/settings/criteria').json()['history']),2)

    def test_07_roles_and_user_management(self):
        # Create users for each role as admin
        for email, role, district, village in [
            ('bidang@example.test', 'bidang', '', ''),
            ('kelurahan@example.test', 'kelurahan', 'Tegal Selatan', 'Debong Tengah'),
            ('kecamatan@example.test', 'kecamatan', 'Tegal Selatan', ''),
        ]:
            r = self.client.post('/api/users', headers=self.headers, json={
                'email': email, 'name': role.title(), 'role': role,
                'district': district, 'village': village, 'is_active': True,
            })
            self.assertEqual(r.status_code, 200, r.text)

        with Session(engine) as db:
            u_bidang = db.exec(select(User).where(User.email == 'bidang@example.test')).first()
            u_kel = db.exec(select(User).where(User.email == 'kelurahan@example.test')).first()
            u_kec = db.exec(select(User).where(User.email == 'kecamatan@example.test')).first()
            h_bidang = {'Authorization': 'Bearer ' + issue_token(u_bidang)}
            h_kel = {'Authorization': 'Bearer ' + issue_token(u_kel)}
            h_kec = {'Authorization': 'Bearer ' + issue_token(u_kec)}

        # Bidang: can manage rincian anggaran & verify musrenbang, cannot manage users or edit criteria or create proposal
        self.assertEqual(self.client.get('/api/users', headers=h_bidang).status_code, 403)
        self.assertEqual(self.client.post('/api/proposals', headers=h_bidang, json={
            'year': 2027, 'proposer': 'Warga', 'dictionary': 'Jalan', 'description': 'Perbaikan jalan',
            'address': 'Jl. Mawar', 'district': 'Tegal Selatan', 'village': 'Debong Tengah', 'category': 'Fisik',
        }).status_code, 403)
        opd_id = self.client.get('/api/pagu-opd', headers=h_bidang).json()['all_opds'][0]['id']
        cat_id = self.client.get('/api/pagu-opd', headers=h_bidang).json()['all_categories'][0]['id']
        r_rincian = self.client.post('/api/rincian-anggaran', headers=h_bidang, json={
            'opd_id': opd_id, 'kategori_belanja_id': cat_id, 'uraian': 'Belanja Jalan', 'nilai': 50000000, 'tahun': 2027,
        })
        self.assertEqual(r_rincian.status_code, 200, r_rincian.text)

        # Kelurahan: can input proposal and validate proposal, cannot access pagu or verify musrenbang
        self.assertEqual(self.client.get('/api/pagu-opd', headers=h_kel).status_code, 403)
        r_prop = self.client.post('/api/proposals', headers=h_kel, json={
            'year': 2027, 'proposer': 'RT 01', 'dictionary': 'Drainase', 'description': 'Normalisasi saluran RT 01',
            'address': 'Jl. Melati', 'district': 'Tegal Selatan', 'village': 'Debong Tengah', 'category': 'Fisik',
        })
        self.assertEqual(r_prop.status_code, 200, r_prop.text)
        prop_id = r_prop.json()['proposal']['id']
        prop_ver = r_prop.json()['proposal']['version']

        r_val_kel = self.client.patch(f'/api/proposals/{prop_id}/validate', headers=h_kel, json={
            'version': prop_ver, 'validation_status': 'Disetujui Kelurahan',
            'validation_notes': 'Sudah sesuai musrenbang kelurahan', 'reason': 'Validasi kelurahan selesai',
        })
        self.assertEqual(r_val_kel.status_code, 200, r_val_kel.text)
        self.assertEqual(self.client.patch(f'/api/proposals/{prop_id}', headers=h_kel, json=self.review_body()).status_code, 403)

        # Kecamatan: can validate kelurahan proposal and input kecamatan proposal
        prop_ver2 = r_val_kel.json()['proposal']['version']
        r_val_kec = self.client.patch(f'/api/proposals/{prop_id}/validate', headers=h_kec, json={
            'version': prop_ver2, 'validation_status': 'Disetujui Kecamatan',
            'validation_notes': 'Diteruskan ke tingkat kota', 'reason': 'Validasi kecamatan selesai',
        })
        self.assertEqual(r_val_kec.status_code, 200, r_val_kec.text)
        self.assertEqual(r_val_kec.json()['proposal']['validation_status'], 'Disetujui Kecamatan')

if __name__ == '__main__': unittest.main()
