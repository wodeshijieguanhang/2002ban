cat > ~/storage/shared/服务器永不炸永不出问题/app.py << 'EOF'
#!/usr/bin/env python3
# -*- coding: utf-8 -*-

from flask import Flask, render_template, request, redirect, url_for, session, jsonify
import os
import time
import requests
import json
from werkzeug.utils import secure_filename

app = Flask(__name__)
app.secret_key = 'honor_wdl_09_nas_secret_key_2026'

PHOTOS_BASE_URL = os.environ.get('PHOTOS_BASE_URL', 'https://changsha-onenas.serveousercontent.com')
NAS_UPLOAD_URL = f"{PHOTOS_BASE_URL}/upload"
VERIFY_PASSWORD = '2002不散'

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PASSWORDS_FILE = os.path.join(BASE_DIR, 'passwords.txt')
CONTACTS_FILE = os.path.join(BASE_DIR, 'contacts.txt')
ADMINS_FILE = os.path.join(BASE_DIR, 'admins.txt')
META_FILE = os.path.join(BASE_DIR, 'photos_meta.json')
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'webp'}

for f in [PASSWORDS_FILE, CONTACTS_FILE, ADMINS_FILE]:
    if not os.path.exists(f):
        open(f, 'w', encoding='utf-8').close()
if not os.path.exists(META_FILE):
    with open(META_FILE, 'w', encoding='utf-8') as f:
        json.dump({}, f)

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def send_photo_to_nas(file_data, filename):
    try:
        files = {'files': (filename, file_data, 'image/jpeg')}
        response = requests.post(NAS_UPLOAD_URL, files=files, timeout=15)
        if response.status_code == 200:
            return response.text.strip()
        return None
    except Exception as e:
        print(f"NAS上传异常: {e}")
        return None

def load_passwords():
    if not os.path.exists(PASSWORDS_FILE):
        return {}
    with open(PASSWORDS_FILE, 'r', encoding='utf-8') as f:
        lines = f.readlines()
    result = {}
    for line in lines:
        line = line.strip()
        if line and ':' in line:
            username, password = line.split(':', 1)
            result[username] = password
    return result

def save_password(username, password):
    if os.path.exists(PASSWORDS_FILE):
        with open(PASSWORDS_FILE, 'r+', encoding='utf-8') as f:
            content = f.read()
            if content and not content.endswith('\n'):
                f.write('\n')
    with open(PASSWORDS_FILE, 'a', encoding='utf-8') as f:
        f.write(f"{username}:{password}\n")

def delete_password(username):
    passwords = load_passwords()
    if username in passwords:
        del passwords[username]
        with open(PASSWORDS_FILE, 'w', encoding='utf-8') as f:
            for u, p in passwords.items():
                f.write(f"{u}:{p}\n")
        return True
    return False

def load_contacts():
    if not os.path.exists(CONTACTS_FILE):
        return {}
    with open(CONTACTS_FILE, 'r', encoding='utf-8') as f:
        lines = f.readlines()
    result = {}
    for line in lines:
        line = line.strip()
        if line and ':' in line:
            parts = line.split(':')
            result[parts[0]] = {
                'qq': parts[1] if len(parts) > 1 else '',
                'wechat': parts[2] if len(parts) > 2 else '',
                'phone': parts[3] if len(parts) > 3 else '',
                'other': parts[4] if len(parts) > 4 else ''
            }
    return result

def save_contact(username, qq='', wechat='', phone='', other=''):
    contacts = load_contacts()
    contacts[username] = {'qq': qq, 'wechat': wechat, 'phone': phone, 'other': other}
    with open(CONTACTS_FILE, 'w', encoding='utf-8') as f:
        for user, info in contacts.items():
            f.write(f"{user}:{info['qq']}:{info['wechat']}:{info['phone']}:{info['other']}\n")

def load_admins():
    if not os.path.exists(ADMINS_FILE):
        return []
    with open(ADMINS_FILE, 'r', encoding='utf-8') as f:
        lines = f.readlines()
    return [line.strip() for line in lines if line.strip()]

def get_all_users():
    return list(load_passwords().keys())

def load_meta():
    with open(META_FILE, 'r', encoding='utf-8') as f:
        return json.load(f)

def save_meta(data):
    with open(META_FILE, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

@app.route('/verify', methods=['GET', 'POST'])
def verify():
    if request.method == 'POST':
        password = request.form.get('password', '')
        if password == VERIFY_PASSWORD:
            session['verified'] = True
            return redirect(url_for('login'))
        return render_template('verify.html', error='密码错误，请重试')
    return render_template('verify.html', error=None)

@app.route('/login', methods=['GET', 'POST'])
def login():
    if not session.get('verified'):
        return redirect(url_for('verify'))
    if request.method == 'POST':
        username = request.form.get('username', '')
        password = request.form.get('password', '')
        passwords = load_passwords()
        if username in passwords and passwords[username] == password:
            session['username'] = username
            session['is_admin'] = username in load_admins()
            return redirect(url_for('index'))
        return render_template('login.html', error='用户名或密码错误')
    return render_template('login.html', error=None)

@app.route('/register', methods=['GET', 'POST'])
def register():
    if not session.get('verified'):
        return redirect(url_for('verify'))
    if request.method == 'POST':
        username = request.form.get('username', '')
        password = request.form.get('password', '')
        confirm_password = request.form.get('confirm_password', '')
        if not username or not password:
            return render_template('register.html', error='用户名和密码不能为空')
        if password != confirm_password:
            return render_template('register.html', error='两次密码输入不一致')
        passwords = load_passwords()
        if username in passwords:
            return render_template('register.html', error='用户名已存在')
        save_password(username, password)
        if 'avatar' in request.files:
            file = request.files['avatar']
            if file and file.filename != '' and allowed_file(file.filename):
                timestamp = str(int(time.time()))
                ext = file.filename.rsplit('.', 1)[1].lower()
                filename = f"{username}_avatar_{timestamp}.{ext}"
                file_data = file.read()
                nas_filename = send_photo_to_nas(file_data, filename)
                if nas_filename:
                    meta = load_meta()
                    meta[nas_filename] = {
                        'username': username,
                        'pending': True,
                        'upload_time': time.strftime('%Y-%m-%d %H:%M:%S')
                    }
                    save_meta(meta)
                    return render_template('register_success.html',
                                          username=username,
                                          avatar_url=f"{PHOTOS_BASE_URL}/{nas_filename}")
                else:
                    return render_template('register.html',
                                          error='账号已创建，但自拍照上传失败，请联系管理员')
        return redirect(url_for('login'))
    return render_template('register.html', error=None)

@app.route('/')
def index():
    if not session.get('verified'):
        return redirect(url_for('verify'))
    if not session.get('username'):
        return redirect(url_for('login'))
    username = session['username']
    is_admin = session.get('is_admin', False)
    meta = load_meta()
    verified_users = []
    for filename, info in meta.items():
        if not info.get('pending', True):
            verified_users.append(info.get('username'))
    contacts = load_contacts()
    filtered_contacts = {u: c for u, c in contacts.items() if u in verified_users or u == username}
    return render_template('index.html',
                          username=username,
                          is_admin=is_admin,
                          contacts=filtered_contacts,
                          all_users=get_all_users())

@app.route('/contact', methods=['POST'])
def update_contact():
    if not session.get('verified') or not session.get('username'):
        return "未登录，请先登录", 403
    username = session['username']
    qq = request.form.get('qq', '')
    wechat = request.form.get('wechat', '')
    phone = request.form.get('phone', '')
    other = request.form.get('other', '')
    save_contact(username, qq, wechat, phone, other)
    return redirect(url_for('index'))

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('verify'))

@app.route('/upload_photo', methods=['GET', 'POST'])
def upload_photo():
    if not session.get('verified'):
        return redirect(url_for('verify'))
    if not session.get('username'):
        return redirect(url_for('login'))
    username = session['username']
    is_admin = session.get('is_admin', False)
    all_users = get_all_users()
    if request.method == 'POST':
        if 'photo' not in request.files:
            return render_template('upload_photo.html', is_admin=is_admin, all_users=all_users, error='请选择照片')
        file = request.files['photo']
        if file.filename == '':
            return render_template('upload_photo.html', is_admin=is_admin, all_users=all_users, error='请选择照片')
        if not allowed_file(file.filename):
            return render_template('upload_photo.html', is_admin=is_admin, all_users=all_users, error='不支持的图片格式')
        timestamp = str(int(time.time()))
        ext = file.filename.rsplit('.', 1)[1].lower()
        filename = f"{username}_{timestamp}.{ext}"
        file_data = file.read()
        nas_filename = send_photo_to_nas(file_data, filename)
        if not nas_filename:
            return render_template('upload_photo.html', is_admin=is_admin, all_users=all_users, error='照片上传到NAS失败')
        is_public = request.form.get('is_public') == 'public'
        allowed_users = request.form.getlist('allowed_users') if not is_public else []
        meta = load_meta()
        meta[nas_filename] = {
            'uploader': username,
            'is_public': is_public,
            'allowed_users': allowed_users,
            'upload_time': time.strftime('%Y-%m-%d %H:%M:%S')
        }
        save_meta(meta)
        return redirect(url_for('index'))
    return render_template('upload_photo.html', is_admin=is_admin, all_users=all_users, error=None)

@app.route('/admin')
def admin_panel():
    if not session.get('verified'):
        return redirect(url_for('verify'))
    username = session.get('username')
    if username not in load_admins():
        return "权限不足，只有管理员可以访问", 403
    meta = load_meta()
    pending_users = []
    for filename, info in meta.items():
        if info.get('pending', False):
            pending_users.append({
                'username': info.get('username', '未知'),
                'avatar': filename,
                'upload_time': info.get('upload_time', '')
            })
    return render_template('admin_panel.html',
                          pending_users=pending_users,
                          PHOTOS_BASE_URL=PHOTOS_BASE_URL)

@app.route('/admin/confirm', methods=['POST'])
def admin_confirm():
    username = session.get('username')
    if username not in load_admins():
        return jsonify({'error': '权限不足'}), 403
    data = request.json
    target_user = data.get('username')
    if not target_user:
        return jsonify({'error': '用户名不能为空'}), 400
    meta = load_meta()
    found = False
    for filename, info in meta.items():
        if info.get('username') == target_user and info.get('pending', False):
            info['pending'] = False
            info['verified_time'] = time.strftime('%Y-%m-%d %H:%M:%S')
            found = True
            break
    if not found:
        return jsonify({'error': '未找到该用户的待审核记录'}), 404
    save_meta(meta)
    passwords = load_passwords()
    if target_user not in passwords:
        save_password(target_user, '123456')
    return jsonify({'success': True, 'message': f'{target_user} 已通过审核'})

@app.route('/admin/reject', methods=['POST'])
def admin_reject():
    username = session.get('username')
    if username not in load_admins():
        return jsonify({'error': '权限不足'}), 403
    data = request.json
    target_user = data.get('username')
    if not target_user:
        return jsonify({'error': '用户名不能为空'}), 400
    meta = load_meta()
    to_delete = []
    for filename, info in meta.items():
        if info.get('username') == target_user and info.get('pending', False):
            to_delete.append(filename)
    if not to_delete:
        return jsonify({'error': '未找到该用户的待审核记录'}), 404
    for filename in to_delete:
        del meta[filename]
    save_meta(meta)
    delete_password(target_user)
    return jsonify({'success': True, 'message': f'{target_user} 已拒绝'})

@app.route('/admin/resend', methods=['POST'])
def admin_resend():
    username = session.get('username')
    if username not in load_admins():
        return jsonify({'error': '权限不足'}), 403
    data = request.json
    target_user = data.get('username')
    if not target_user:
        return jsonify({'error': '用户名不能为空'}), 400
    meta = load_meta()
    found = False
    for filename, info in meta.items():
        if info.get('username') == target_user:
            info['pending'] = True
            info['resend_time'] = time.strftime('%Y-%m-%d %H:%M:%S')
            found = True
            break
    if not found:
        return jsonify({'error': '未找到该用户'}), 404
    save_meta(meta)
    return jsonify({'success': True, 'message': f'已向 {target_user} 发送重新拍照请求'})

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
EOF