import unittest
import os
import json
import sqlite3
from app import app, DB_PATH, init_db

class StudentGrievanceSystemTestCase(unittest.TestCase):
    def setUp(self):
        # Configure app for testing
        app.config['TESTING'] = True
        app.config['WTF_CSRF_ENABLED'] = False
        
        # Use a temporary database for testing
        self.db_fd = 'test_grievances.db'
        import app as app_module
        app_module.DB_PATH = self.db_fd
        
        # Remove test DB if it exists from a previous crash
        if os.path.exists(self.db_fd):
            os.remove(self.db_fd)
            
        init_db()
        self.client = app.test_client()

    def tearDown(self):
        # Close and remove the temporary database
        if os.path.exists(self.db_fd):
            os.remove(self.db_fd)

    def test_database_initialization(self):
        conn = sqlite3.connect(self.db_fd)
        cursor = conn.cursor()
        
        # Verify tables exist
        tables = cursor.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
        table_names = [t[0] for t in tables]
        
        self.assertIn('students', table_names)
        self.assertIn('admins', table_names)
        self.assertIn('complaints', table_names)
        self.assertIn('feedbacks', table_names)
        
        # Verify default admin was created
        admin = cursor.execute("SELECT username FROM admins").fetchone()
        self.assertEqual(admin[0], 'admin')
        conn.close()

    def test_student_auth_flow(self):
        # 1. Register student
        reg_payload = {
            'name': 'Test Student',
            'email': 'student@university.edu',
            'department': 'Computer Science',
            'password': 'password123'
        }
        response = self.client.post('/api/auth/register', 
                                    data=json.dumps(reg_payload),
                                    content_type='application/json')
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'Registration successful', response.data)

        # 2. Try duplicate registration
        response_dup = self.client.post('/api/auth/register', 
                                        data=json.dumps(reg_payload),
                                        content_type='application/json')
        self.assertEqual(response_dup.status_code, 400)
        self.assertIn(b'Email is already registered', response_dup.data)

        # 3. Log in student
        login_payload = {
            'email': 'student@university.edu',
            'password': 'password123'
        }
        response_login = self.client.post('/api/auth/login', 
                                         data=json.dumps(login_payload),
                                         content_type='application/json')
        self.assertEqual(response_login.status_code, 200)
        self.assertIn(b'Login successful', response_login.data)
        
        # 4. Check user status
        response_me = self.client.get('/api/me')
        self.assertEqual(response_me.status_code, 200)
        self.assertIn(b'student', response_me.data)
        self.assertIn(b'student@university.edu', response_me.data)

    def test_complaint_and_admin_workflow(self):
        # 1. Register and login student
        self.client.post('/api/auth/register', 
                         data=json.dumps({
                             'name': 'Bob Smith',
                             'email': 'bob@uni.edu',
                             'department': 'Mechanical Engineering',
                             'password': 'password'
                         }),
                         content_type='application/json')
        
        self.client.post('/api/auth/login', 
                         data=json.dumps({
                             'email': 'bob@uni.edu',
                             'password': 'password'
                         }),
                         content_type='application/json')

        # 2. Submit complaint
        complaint_payload = {
            'title': 'Leaky ceiling in Hostel B',
            'category': 'Hostel',
            'description': 'Water is leaking from the ceiling in Room 204. It has damaged my study books.'
        }
        response = self.client.post('/api/complaints', data=complaint_payload)
        self.assertEqual(response.status_code, 200)
        
        # Get complaint ID from response
        res_data = json.loads(response.data.decode('utf-8'))
        complaint_id = res_data['complaint_id']
        self.assertTrue(complaint_id > 0)

        # 3. Log out student, login admin
        self.client.post('/api/auth/logout')
        self.client.post('/api/auth/admin/login', 
                         data=json.dumps({
                             'username': 'admin',
                             'password': 'admin123'
                         }),
                         content_type='application/json')

        # 4. Verify admin can fetch the complaint and stats
        res_stats = self.client.get('/api/stats')
        self.assertEqual(res_stats.status_code, 200)
        stats_data = json.loads(res_stats.data.decode('utf-8'))
        self.assertEqual(stats_data['total'], 1)
        self.assertEqual(stats_data['pending'], 1)

        # 5. Update complaint status to In Progress
        res_update = self.client.post(f'/api/complaints/{complaint_id}/status',
                                      data=json.dumps({'status': 'In Progress'}),
                                      content_type='application/json')
        self.assertEqual(res_update.status_code, 200)

        # 6. Update complaint status to Resolved
        res_resolve = self.client.post(f'/api/complaints/{complaint_id}/status',
                                      data=json.dumps({'status': 'Resolved'}),
                                      content_type='application/json')
        self.assertEqual(res_resolve.status_code, 200)

        # 7. Log out admin, login student again to submit feedback
        self.client.post('/api/auth/logout')
        self.client.post('/api/auth/login', 
                         data=json.dumps({
                             'email': 'bob@uni.edu',
                             'password': 'password'
                         }),
                         content_type='application/json')

        # 8. Submit feedback rating 5 stars
        feedback_payload = {
            'rating': 5,
            'comments': 'Great, fixed it in 2 hours!'
        }
        res_feedback = self.client.post(f'/api/complaints/{complaint_id}/feedback',
                                        data=json.dumps(feedback_payload),
                                        content_type='application/json')
        self.assertEqual(res_feedback.status_code, 200)
        self.assertIn(b'Feedback submitted successfully', res_feedback.data)

        # 9. Log out student, login admin, check stats shows the feedback
        self.client.post('/api/auth/logout')
        self.client.post('/api/auth/admin/login', 
                         data=json.dumps({
                             'username': 'admin',
                             'password': 'admin123'
                         }),
                         content_type='application/json')
                         
        res_stats_final = self.client.get('/api/stats')
        final_stats = json.loads(res_stats_final.data.decode('utf-8'))
        self.assertEqual(final_stats['resolved'], 1)
        self.assertEqual(len(final_stats['recent_feedbacks']), 1)
        self.assertEqual(final_stats['recent_feedbacks'][0]['rating'], 5)
        self.assertEqual(final_stats['recent_feedbacks'][0]['comments'], 'Great, fixed it in 2 hours!')

if __name__ == '__main__':
    unittest.main()
