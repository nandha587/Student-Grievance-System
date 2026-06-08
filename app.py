import os
import sqlite3
import csv
import io
from datetime import datetime
from flask import Flask, request, jsonify, session, render_template, send_from_directory, Response
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename

app = Flask(__name__, static_folder='static', template_folder='templates')
app.secret_key = 'super_secret_key_for_student_grievance_system' # Use a secure key in production
DB_PATH = 'grievances.db'
UPLOAD_FOLDER = os.path.join('static', 'uploads')
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'pdf', 'doc', 'docx', 'txt'}

app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024 # 16 MB limit
app.config['SESSION_COOKIE_HTTPONLY'] = True
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'

# Ensure upload directory exists
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

def get_db_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Create students table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS students (
            student_id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            department TEXT NOT NULL,
            password TEXT NOT NULL,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # Create admins table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS admins (
            admin_id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL
        )
    ''')
    
    # Create complaints table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS complaints (
            complaint_id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL,
            category TEXT NOT NULL,
            title TEXT NOT NULL,
            description TEXT NOT NULL,
            evidence_path TEXT,
            status TEXT DEFAULT 'Pending',
            is_escalated INTEGER DEFAULT 0,
            date_submitted DATETIME DEFAULT CURRENT_TIMESTAMP,
            last_updated DATETIME DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(student_id) REFERENCES students(student_id)
        )
    ''')
    
    # Migration: Add is_escalated column if missing in existing db
    try:
        cursor.execute('ALTER TABLE complaints ADD COLUMN is_escalated INTEGER DEFAULT 0')
    except sqlite3.OperationalError:
        pass
    
    # Create feedbacks table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS feedbacks (
            feedback_id INTEGER PRIMARY KEY AUTOINCREMENT,
            complaint_id INTEGER UNIQUE NOT NULL,
            rating INTEGER NOT NULL,
            comments TEXT,
            date_submitted DATETIME DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(complaint_id) REFERENCES complaints(complaint_id)
        )
    ''')

    # Create comments table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS comments (
            comment_id INTEGER PRIMARY KEY AUTOINCREMENT,
            complaint_id INTEGER NOT NULL,
            author_role TEXT NOT NULL,
            author_name TEXT NOT NULL,
            text TEXT NOT NULL,
            date_submitted DATETIME DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(complaint_id) REFERENCES complaints(complaint_id)
        )
    ''')

    # Create notification_logs table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS notification_logs (
            notification_id INTEGER PRIMARY KEY AUTOINCREMENT,
            recipient_email TEXT NOT NULL,
            subject TEXT NOT NULL,
            body TEXT NOT NULL,
            sent_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    # Create categories table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS categories (
            category_id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE NOT NULL
        )
    ''')
    
    # Insert default admin if none exist
    cursor.execute('SELECT COUNT(*) FROM admins')
    if cursor.fetchone()[0] == 0:
        hashed_pw = generate_password_hash('admin123')
        cursor.execute('INSERT INTO admins (username, password) VALUES (?, ?)', ('admin', hashed_pw))
        print("Default admin created: admin / admin123")
        
    # Insert default categories if none exist
    cursor.execute('SELECT COUNT(*) FROM categories')
    if cursor.fetchone()[0] == 0:
        defaults = ['Hostel', 'Academics', 'Infrastructure', 'Finance', 'Others']
        for cat in defaults:
            cursor.execute('INSERT OR IGNORE INTO categories (name) VALUES (?)', (cat,))
        print("Default categories seeded")
        
    conn.commit()
    conn.close()

# Initialize DB on start
init_db()

def send_simulated_email(recipient_email, subject, body):
    conn = get_db_connection()
    try:
        conn.execute(
            'INSERT INTO notification_logs (recipient_email, subject, body) VALUES (?, ?, ?)',
            (recipient_email, subject, body)
        )
        conn.commit()
    except Exception as e:
        app.logger.error(f"Failed to log notification: {str(e)}")
    finally:
        conn.close()

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

# Serve HTML Frontend
@app.route('/')
def home():
    return render_template('index.html')

# Get current user session info
@app.route('/api/me', methods=['GET'])
def get_me():
    if 'student_id' in session:
        conn = get_db_connection()
        student = conn.execute('SELECT student_id, name, email, department FROM students WHERE student_id = ?', (session['student_id'],)).fetchone()
        conn.close()
        if student:
            return jsonify({'role': 'student', 'user': dict(student)})
    elif 'admin_id' in session:
        conn = get_db_connection()
        admin = conn.execute('SELECT admin_id, username FROM admins WHERE admin_id = ?', (session['admin_id'],)).fetchone()
        conn.close()
        if admin:
            return jsonify({'role': 'admin', 'user': dict(admin)})
    
    return jsonify({'role': 'guest'})

# Auth Routes
@app.route('/api/auth/register', methods=['POST'])
def register():
    data = request.json
    if not data or not all(k in data for k in ('name', 'email', 'department', 'password')):
        return jsonify({'error': 'Missing required fields'}), 400
        
    name = data['name'].strip()
    email = data['email'].strip().lower()
    department = data['department'].strip()
    password = data['password']
    
    if not name or not email or not department or not password:
        return jsonify({'error': 'Fields cannot be empty'}), 400
        
    hashed_pw = generate_password_hash(password)
    
    conn = get_db_connection()
    try:
        conn.execute(
            'INSERT INTO students (name, email, department, password) VALUES (?, ?, ?, ?)',
            (name, email, department, hashed_pw)
        )
        conn.commit()
        return jsonify({'message': 'Registration successful. You can now log in.'})
    except sqlite3.IntegrityError:
        return jsonify({'error': 'Email is already registered'}), 400
    finally:
        conn.close()

@app.route('/api/auth/login', methods=['POST'])
def login():
    data = request.json
    if not data or not all(k in data for k in ('email', 'password')):
        return jsonify({'error': 'Missing email or password'}), 400
        
    email = data['email'].strip().lower()
    password = data['password']
    
    conn = get_db_connection()
    student = conn.execute('SELECT * FROM students WHERE email = ?', (email,)).fetchone()
    conn.close()
    
    if student and check_password_hash(student['password'], password):
        session.clear()
        session['student_id'] = student['student_id']
        session['name'] = student['name']
        session['role'] = 'student'
        return jsonify({'message': 'Login successful', 'role': 'student', 'user': {
            'student_id': student['student_id'],
            'name': student['name'],
            'email': student['email'],
            'department': student['department']
        }})
    else:
        return jsonify({'error': 'Invalid email or password'}), 401

@app.route('/api/auth/admin/login', methods=['POST'])
def admin_login():
    data = request.json
    if not data or not all(k in data for k in ('username', 'password')):
        return jsonify({'error': 'Missing username or password'}), 400
        
    username = data['username'].strip()
    password = data['password']
    
    conn = get_db_connection()
    admin = conn.execute('SELECT * FROM admins WHERE username = ?', (username,)).fetchone()
    conn.close()
    
    if admin and check_password_hash(admin['password'], password):
        session.clear()
        session['admin_id'] = admin['admin_id']
        session['username'] = admin['username']
        session['role'] = 'admin'
        return jsonify({'message': 'Admin login successful', 'role': 'admin', 'user': {
            'admin_id': admin['admin_id'],
            'username': admin['username']
        }})
    else:
        return jsonify({'error': 'Invalid admin username or password'}), 401

@app.route('/api/auth/logout', methods=['POST'])
def logout():
    session.clear()
    return jsonify({'message': 'Logged out successfully'})

# Student Complaint Routes
@app.route('/api/complaints', methods=['POST'])
def submit_complaint():
    if 'student_id' not in session:
        return jsonify({'error': 'Unauthorized. Please log in as a student.'}), 401
        
    category = request.form.get('category')
    title = request.form.get('title')
    description = request.form.get('description')
    
    if not all([category, title, description]):
        return jsonify({'error': 'Category, Title, and Description are required'}), 400
        
    evidence_path = None
    if 'evidence' in request.files:
        file = request.files['evidence']
        if file and file.filename != '' and allowed_file(file.filename):
            filename = secure_filename(f"{datetime.utcnow().timestamp()}_{file.filename}")
            filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            file.save(filepath)
            evidence_path = f"/static/uploads/{filename}"
            
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        'INSERT INTO complaints (student_id, category, title, description, evidence_path) VALUES (?, ?, ?, ?, ?)',
        (session['student_id'], category, title, description, evidence_path)
    )
    complaint_id = cursor.lastrowid
    conn.commit()
    conn.close()
    
    # Send simulated email to department/admin
    send_simulated_email(
        'admin@college.edu',
        f"New Complaint Submitted - ID #{complaint_id}",
        f"A new complaint titled '{title}' in category '{category}' has been submitted by student {session['name']}."
    )
    
    return jsonify({'message': 'Complaint submitted successfully', 'complaint_id': complaint_id})

@app.route('/api/complaints', methods=['GET'])
def get_complaints():
    conn = get_db_connection()
    if 'student_id' in session:
        # Student views their own complaints
        complaints = conn.execute(
            '''SELECT c.*, f.rating, f.comments as feedback_comments 
               FROM complaints c 
               LEFT JOIN feedbacks f ON c.complaint_id = f.complaint_id 
               WHERE c.student_id = ? 
               ORDER BY c.date_submitted DESC''',
            (session['student_id'],)
        ).fetchall()
        result = [dict(row) for row in complaints]
    elif 'admin_id' in session:
        # Admin views all complaints with student details
        complaints = conn.execute(
            '''SELECT c.*, s.name as student_name, s.email as student_email, s.department as student_department,
                      f.rating, f.comments as feedback_comments
               FROM complaints c
               JOIN students s ON c.student_id = s.student_id
               LEFT JOIN feedbacks f ON c.complaint_id = f.complaint_id
               ORDER BY c.date_submitted DESC'''
        ).fetchall()
        result = [dict(row) for row in complaints]
    else:
        conn.close()
        return jsonify({'error': 'Unauthorized'}), 401
        
    conn.close()
    return jsonify(result)

@app.route('/api/complaints/<int:complaint_id>', methods=['GET'])
def get_complaint_details(complaint_id):
    conn = get_db_connection()
    complaint = conn.execute(
        '''SELECT c.*, s.name as student_name, s.email as student_email, s.department as student_department,
                  f.rating, f.comments as feedback_comments
           FROM complaints c
           JOIN students s ON c.student_id = s.student_id
           LEFT JOIN feedbacks f ON c.complaint_id = f.complaint_id
           WHERE c.complaint_id = ?''',
        (complaint_id,)
    ).fetchone()
    conn.close()
    
    if not complaint:
        return jsonify({'error': 'Complaint not found'}), 404
        
    # Security check: Students can only view their own complaints
    if 'student_id' in session and complaint['student_id'] != session['student_id']:
        return jsonify({'error': 'Unauthorized'}), 403
    elif 'admin_id' not in session and 'student_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
        
    return jsonify(dict(complaint))

# Admin Update Route
@app.route('/api/complaints/<int:complaint_id>/status', methods=['POST'])
def update_status(complaint_id):
    if 'admin_id' not in session:
        return jsonify({'error': 'Unauthorized. Admin access required.'}), 401
        
    data = request.json
    if not data or 'status' not in data:
        return jsonify({'error': 'Status is required'}), 400
        
    status = data['status']
    if status not in ['Pending', 'In Progress', 'Resolved', 'Rejected']:
        return jsonify({'error': 'Invalid status'}), 400
        
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Check if complaint exists
    complaint = cursor.execute('SELECT * FROM complaints WHERE complaint_id = ?', (complaint_id,)).fetchone()
    if not complaint:
        conn.close()
        return jsonify({'error': 'Complaint not found'}), 404
        
    cursor.execute(
        'UPDATE complaints SET status = ?, last_updated = CURRENT_TIMESTAMP WHERE complaint_id = ?',
        (status, complaint_id)
    )
    
    # Get student email and name
    student = cursor.execute('SELECT email, name FROM students WHERE student_id = ?', (complaint['student_id'],)).fetchone()
    conn.commit()
    
    if student:
        send_simulated_email(
            student['email'],
            f"Complaint Status Update - ID #{complaint_id}",
            f"Hello {student['name']},\n\nThe status of your complaint '{complaint['title']}' has been updated to '{status}'."
        )
        
    conn.close()
    return jsonify({'message': f'Complaint status updated to {status}'})

# Student Feedback Route
@app.route('/api/complaints/<int:complaint_id>/feedback', methods=['POST'])
def submit_feedback(complaint_id):
    if 'student_id' not in session:
        return jsonify({'error': 'Unauthorized. Student access required.'}), 401
        
    data = request.json
    if not data or 'rating' not in data:
        return jsonify({'error': 'Rating is required'}), 400
        
    rating = int(data['rating'])
    comments = data.get('comments', '').strip()
    
    if rating < 1 or rating > 5:
        return jsonify({'error': 'Rating must be between 1 and 5'}), 400
        
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Check if complaint exists, belongs to student, and is resolved
    complaint = cursor.execute(
        'SELECT * FROM complaints WHERE complaint_id = ? AND student_id = ?',
        (complaint_id, session['student_id'])
    ).fetchone()
    
    if not complaint:
        conn.close()
        return jsonify({'error': 'Complaint not found or does not belong to you'}), 404
        
    if complaint['status'] != 'Resolved':
        conn.close()
        return jsonify({'error': 'You can only give feedback on resolved complaints.'}), 400
        
    try:
        cursor.execute(
            'INSERT INTO feedbacks (complaint_id, rating, comments) VALUES (?, ?, ?)',
            (complaint_id, rating, comments)
        )
        conn.commit()
        
        # Notify admin of feedback
        send_simulated_email(
            'admin@college.edu',
            f"New Feedback Received - Complaint #{complaint_id}",
            f"Student {session['name']} has submitted feedback rating ({rating}/5) for complaint '{complaint['title']}'."
        )
        
        return jsonify({'message': 'Feedback submitted successfully'})
    except sqlite3.IntegrityError:
        return jsonify({'error': 'Feedback already submitted for this complaint'}), 400
    finally:
        conn.close()

# Admin Stats Endpoint
@app.route('/api/stats', methods=['GET'])
def get_stats():
    if 'admin_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
        
    conn = get_db_connection()
    
    stats = {}
    stats['total'] = conn.execute('SELECT COUNT(*) FROM complaints').fetchone()[0]
    stats['pending'] = conn.execute("SELECT COUNT(*) FROM complaints WHERE status = 'Pending'").fetchone()[0]
    stats['in_progress'] = conn.execute("SELECT COUNT(*) FROM complaints WHERE status = 'In Progress'").fetchone()[0]
    stats['resolved'] = conn.execute("SELECT COUNT(*) FROM complaints WHERE status = 'Resolved'").fetchone()[0]
    stats['rejected'] = conn.execute("SELECT COUNT(*) FROM complaints WHERE status = 'Rejected'").fetchone()[0]
    
    # Count by category
    categories = conn.execute('SELECT category, COUNT(*) as count FROM complaints GROUP BY category').fetchall()
    stats['categories'] = {row['category']: row['count'] for row in categories}
    
    # Recent feedbacks
    feedbacks = conn.execute(
        '''SELECT f.*, c.title as complaint_title, s.name as student_name
           FROM feedbacks f
           JOIN complaints c ON f.complaint_id = c.complaint_id
           JOIN students s ON c.student_id = s.student_id
           ORDER BY f.date_submitted DESC LIMIT 5'''
    ).fetchall()
    stats['recent_feedbacks'] = [dict(row) for row in feedbacks]
    
    conn.close()
    return jsonify(stats)

# Generate CSV Report
@app.route('/api/reports/download', methods=['GET'])
def download_report():
    if 'admin_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
        
    conn = get_db_connection()
    complaints = conn.execute(
        '''SELECT c.complaint_id, c.title, c.category, c.status, c.is_escalated, c.date_submitted, c.last_updated,
                  s.name as student_name, s.email as student_email, s.department as student_department,
                  f.rating as feedback_rating, f.comments as feedback_comments
           FROM complaints c
           JOIN students s ON c.student_id = s.student_id
           LEFT JOIN feedbacks f ON c.complaint_id = f.complaint_id
           ORDER BY c.date_submitted DESC'''
    ).fetchall()
    conn.close()
    
    output = io.StringIO()
    writer = csv.writer(output)
    
    # Headers
    writer.writerow([
        'Complaint ID', 'Title', 'Category', 'Status', 'Is Escalated', 'Date Submitted', 'Last Updated',
        'Student Name', 'Student Email', 'Department', 'Feedback Rating (1-5)', 'Feedback Comments'
    ])
    
    for row in complaints:
        writer.writerow([
            row['complaint_id'], row['title'], row['category'], row['status'],
            'Yes' if row['is_escalated'] == 1 else 'No', row['date_submitted'], row['last_updated'],
            row['student_name'], row['student_email'], row['student_department'],
            row['feedback_rating'] if row['feedback_rating'] else 'N/A',
            row['feedback_comments'] if row['feedback_comments'] else ''
        ])
        
    response = Response(output.getvalue(), mimetype='text/csv')
    response.headers['Content-Disposition'] = f"attachment; filename=grievances_report_{datetime.now().strftime('%Y%m%d')}.csv"
    return response

# Category Manager, Comments, Notifications and Escalations Endpoints

@app.route('/api/notifications', methods=['GET'])
def get_notifications():
    if 'admin_id' not in session and 'student_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
        
    conn = get_db_connection()
    if 'admin_id' in session:
        logs = conn.execute('SELECT * FROM notification_logs ORDER BY sent_at DESC').fetchall()
    else:
        student = conn.execute('SELECT email FROM students WHERE student_id = ?', (session['student_id'],)).fetchone()
        if not student:
            conn.close()
            return jsonify({'error': 'Student not found'}), 404
        logs = conn.execute('SELECT * FROM notification_logs WHERE recipient_email = ? ORDER BY sent_at DESC', (student['email'],)).fetchall()
        
    conn.close()
    return jsonify([dict(row) for row in logs])

@app.route('/api/complaints/<int:complaint_id>/escalate', methods=['POST'])
def escalate_complaint(complaint_id):
    if 'student_id' not in session:
        return jsonify({'error': 'Unauthorized. Student access required.'}), 401
        
    conn = get_db_connection()
    cursor = conn.cursor()
    
    complaint = cursor.execute('SELECT * FROM complaints WHERE complaint_id = ? AND student_id = ?', (complaint_id, session['student_id'])).fetchone()
    if not complaint:
        conn.close()
        return jsonify({'error': 'Complaint not found or does not belong to you'}), 404
        
    if complaint['status'] in ['Resolved', 'Rejected']:
        conn.close()
        return jsonify({'error': 'Cannot escalate resolved or rejected complaints.'}), 400
        
    if complaint['is_escalated'] == 1:
        conn.close()
        return jsonify({'error': 'Complaint is already escalated.'}), 400
        
    cursor.execute(
        'UPDATE complaints SET is_escalated = 1, last_updated = CURRENT_TIMESTAMP WHERE complaint_id = ?',
        (complaint_id,)
    )
    conn.commit()
    
    send_simulated_email(
        'admin@college.edu',
        f"URGENT: Complaint Escalated - ID #{complaint_id}",
        f"Student {session['name']} has escalated complaint '{complaint['title']}' to senior management."
    )
    
    conn.close()
    return jsonify({'message': 'Complaint successfully escalated to senior management.'})

@app.route('/api/complaints/<int:complaint_id>/comments', methods=['GET'])
def get_comments(complaint_id):
    if 'student_id' not in session and 'admin_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
        
    conn = get_db_connection()
    complaint = conn.execute('SELECT student_id FROM complaints WHERE complaint_id = ?', (complaint_id,)).fetchone()
    if not complaint:
        conn.close()
        return jsonify({'error': 'Complaint not found'}), 404
        
    if 'student_id' in session and complaint['student_id'] != session['student_id']:
        conn.close()
        return jsonify({'error': 'Unauthorized'}), 403
        
    comments = conn.execute('SELECT * FROM comments WHERE complaint_id = ? ORDER BY date_submitted ASC', (complaint_id,)).fetchall()
    conn.close()
    return jsonify([dict(row) for row in comments])

@app.route('/api/complaints/<int:complaint_id>/comments', methods=['POST'])
def post_comment(complaint_id):
    if 'student_id' not in session and 'admin_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
        
    data = request.json
    if not data or 'text' not in data or not data['text'].strip():
        return jsonify({'error': 'Comment text is required'}), 400
        
    text = data['text'].strip()
    
    conn = get_db_connection()
    cursor = conn.cursor()
    
    complaint = cursor.execute('SELECT c.*, s.email as student_email, s.name as student_name FROM complaints c JOIN students s ON c.student_id = s.student_id WHERE c.complaint_id = ?', (complaint_id,)).fetchone()
    if not complaint:
        conn.close()
        return jsonify({'error': 'Complaint not found'}), 404
        
    if 'student_id' in session:
        if complaint['student_id'] != session['student_id']:
            conn.close()
            return jsonify({'error': 'Unauthorized'}), 403
        author_role = 'student'
        author_name = session['name']
        recipient_email = 'admin@college.edu'
        email_subject = f"New Comment on Complaint #{complaint_id} by {author_name}"
    else:
        author_role = 'admin'
        author_name = session['username']
        recipient_email = complaint['student_email']
        email_subject = f"Admin Response on Complaint #{complaint_id}"
        
    cursor.execute(
        'INSERT INTO comments (complaint_id, author_role, author_name, text) VALUES (?, ?, ?, ?)',
        (complaint_id, author_role, author_name, text)
    )
    cursor.execute(
        'UPDATE complaints SET last_updated = CURRENT_TIMESTAMP WHERE complaint_id = ?',
        (complaint_id,)
    )
    conn.commit()
    
    send_simulated_email(
        recipient_email,
        email_subject,
        f"Hello,\n\nA new comment has been posted by {author_name}:\n\n\"{text}\"\n\nView details inside the portal."
    )
    
    conn.close()
    return jsonify({'message': 'Comment posted successfully'})

@app.route('/api/categories', methods=['GET'])
def get_categories():
    conn = get_db_connection()
    cats = conn.execute('SELECT name FROM categories ORDER BY name ASC').fetchall()
    conn.close()
    return jsonify([row['name'] for row in cats])

@app.route('/api/admin/categories', methods=['POST'])
def add_category():
    if 'admin_id' not in session:
        return jsonify({'error': 'Unauthorized. Admin access required.'}), 401
        
    data = request.json
    if not data or 'name' not in data or not data['name'].strip():
        return jsonify({'error': 'Category name is required'}), 400
        
    name = data['name'].strip()
    
    conn = get_db_connection()
    try:
        conn.execute('INSERT INTO categories (name) VALUES (?)', (name,))
        conn.commit()
        return jsonify({'message': f'Category {name} added successfully'})
    except sqlite3.IntegrityError:
        return jsonify({'error': 'Category already exists'}), 400
    finally:
        conn.close()

@app.route('/api/admin/categories/<string:name>', methods=['DELETE'])
def delete_category(name):
    if 'admin_id' not in session:
        return jsonify({'error': 'Unauthorized. Admin access required.'}), 401
        
    conn = get_db_connection()
    cursor = conn.cursor()
    cat = cursor.execute('SELECT * FROM categories WHERE name = ?', (name,)).fetchone()
    if not cat:
        conn.close()
        return jsonify({'error': 'Category not found'}), 404
        
    cursor.execute('DELETE FROM categories WHERE name = ?', (name,))
    conn.commit()
    conn.close()
    return jsonify({'message': f'Category {name} deleted successfully'})

# Global Exception Handler to avoid information leakage in case of database or runtime errors
@app.errorhandler(Exception)
def handle_exception(e):
    app.logger.error(f"Unhandled Exception: {str(e)}")
    return jsonify({"error": "An unexpected error occurred. Please try again later."}), 500

if __name__ == '__main__':
    app.run(debug=True, port=5000)
