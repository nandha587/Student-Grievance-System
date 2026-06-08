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

    def test_new_features_workflow(self):
        # 1. Register student
        self.client.post('/api/auth/register', 
                         data=json.dumps({
                             'name': 'Alice Green',
                             'email': 'alice@uni.edu',
                             'department': 'Civil Engineering',
                             'password': 'password'
                         }),
                         content_type='application/json')
        
        # 2. Login student
        self.client.post('/api/auth/login', 
                         data=json.dumps({
                             'email': 'alice@uni.edu',
                             'password': 'password'
                         }),
                         content_type='application/json')

        # 3. Test GET /api/categories
        res_cats = self.client.get('/api/categories')
        self.assertEqual(res_cats.status_code, 200)
        cats = json.loads(res_cats.data.decode('utf-8'))
        self.assertIn('Hostel', cats)
        self.assertIn('Academics', cats)

        # 4. Try adding category as student (should fail)
        res_add_fail = self.client.post('/api/admin/categories',
                                        data=json.dumps({'name': 'Sports'}),
                                        content_type='application/json')
        self.assertEqual(res_add_fail.status_code, 401)

        # 5. Submit complaint
        complaint_payload = {
            'title': 'No water in hostel shower',
            'category': 'Hostel',
            'description': 'There has been no water in the second-floor hostel B shower for two days.'
        }
        res_comp = self.client.post('/api/complaints', data=complaint_payload)
        self.assertEqual(res_comp.status_code, 200)
        comp_id = json.loads(res_comp.data.decode('utf-8'))['complaint_id']

        # 6. Post a comment as student
        res_comm_stud = self.client.post(f'/api/complaints/{comp_id}/comments',
                                         data=json.dumps({'text': 'Any update on this?'}),
                                         content_type='application/json')
        self.assertEqual(res_comm_stud.status_code, 200)

        # 7. Get comments as student
        res_get_comm = self.client.get(f'/api/complaints/{comp_id}/comments')
        self.assertEqual(res_get_comm.status_code, 200)
        comments = json.loads(res_get_comm.data.decode('utf-8'))
        self.assertEqual(len(comments), 1)
        self.assertEqual(comments[0]['text'], 'Any update on this?')
        self.assertEqual(comments[0]['author_role'], 'student')

        # 8. Escalate complaint
        res_esc = self.client.post(f'/api/complaints/{comp_id}/escalate')
        self.assertEqual(res_esc.status_code, 200)
        self.assertIn(b'successfully escalated', res_esc.data)

        # 9. Try escalating again (should fail)
        res_esc_again = self.client.post(f'/api/complaints/{comp_id}/escalate')
        self.assertEqual(res_esc_again.status_code, 400)

        # 10. Fetch notifications as student (should have 0, since student only gets notified of admin responses)
        res_notif_stud = self.client.get('/api/notifications')
        self.assertEqual(res_notif_stud.status_code, 200)
        notifs_stud = json.loads(res_notif_stud.data.decode('utf-8'))
        self.assertEqual(len(notifs_stud), 0)

        # 11. Log out student, login admin
        self.client.post('/api/auth/logout')
        self.client.post('/api/auth/admin/login', 
                         data=json.dumps({
                             'username': 'admin',
                             'password': 'admin123'
                         }),
                         content_type='application/json')

        # 12. Add category as admin
        res_add_cat = self.client.post('/api/admin/categories',
                                       data=json.dumps({'name': 'Sports'}),
                                       content_type='application/json')
        self.assertEqual(res_add_cat.status_code, 200)

        # Verify category exists
        res_cats_updated = self.client.get('/api/categories')
        cats_updated = json.loads(res_cats_updated.data.decode('utf-8'))
        self.assertIn('Sports', cats_updated)

        # 13. Delete category as admin
        res_del_cat = self.client.delete('/api/admin/categories/Sports')
        self.assertEqual(res_del_cat.status_code, 200)

        # Verify category deleted
        res_cats_final = self.client.get('/api/categories')
        cats_final = json.loads(res_cats_final.data.decode('utf-8'))
        self.assertNotIn('Sports', cats_final)

        # 14. Post comment as admin (this triggers notification to the student)
        res_comm_admin = self.client.post(f'/api/complaints/{comp_id}/comments',
                                          data=json.dumps({'text': 'Plumber is on the way.'}),
                                          content_type='application/json')
        self.assertEqual(res_comm_admin.status_code, 200)

        # 15. Fetch all notifications as admin
        res_notif_admin = self.client.get('/api/notifications')
        self.assertEqual(res_notif_admin.status_code, 200)
        notifs_admin = json.loads(res_notif_admin.data.decode('utf-8'))
        self.assertTrue(len(notifs_admin) >= 2)

        # 16. Verify admin can view complaint details with is_escalated=1
        res_comp_details = self.client.get(f'/api/complaints/{comp_id}')
        self.assertEqual(res_comp_details.status_code, 200)
        comp_details = json.loads(res_comp_details.data.decode('utf-8'))
        self.assertEqual(comp_details['is_escalated'], 1)

        # 17. Log out admin, login student again to verify student got comment notification
        self.client.post('/api/auth/logout')
        self.client.post('/api/auth/login', 
                         data=json.dumps({
                             'email': 'alice@uni.edu',
                             'password': 'password'
                         }),
                         content_type='application/json')
        
        res_notif_stud_after = self.client.get('/api/notifications')
        self.assertEqual(res_notif_stud_after.status_code, 200)
        notifs_stud_after = json.loads(res_notif_stud_after.data.decode('utf-8'))
        self.assertEqual(len(notifs_stud_after), 1)
        self.assertEqual(notifs_stud_after[0]['recipient_email'], 'alice@uni.edu')
        self.assertIn('Admin Response', notifs_stud_after[0]['subject'])

if __name__ == '__main__':
    unittest.main()
