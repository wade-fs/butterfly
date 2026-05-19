from flask import Flask, render_template, request, jsonify, send_from_directory
import json
import os
import hashlib
from werkzeug.utils import secure_filename

app = Flask(__name__)
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_FILE = os.path.join(BASE_DIR, 'butterfly_data.json')
IMG_DIR = os.path.join(BASE_DIR, 'images')

def load_db():
    if os.path.exists(DATA_FILE):
        with open(DATA_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    return {}

def save_db(db):
    with open(DATA_FILE, 'w', encoding='utf-8') as f:
        json.dump(db, f, ensure_ascii=False, indent=2)

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/api/data')
def get_data():
    return jsonify(load_db())

@app.route('/api/save', methods=['POST'])
def save_species():
    data = request.json
    family_name = data.get('family')
    species_name = data.get('name')
    new_desc = data.get('desc')
    
    db = load_db()
    if family_name in db:
        for sp in db[family_name]:
            if sp['name'] == species_name:
                sp['desc'] = new_desc
                save_db(db)
                return jsonify({"status": "success"})
    return jsonify({"status": "error", "message": "Species not found"}), 404

@app.route('/api/upload', methods=['POST'])
def upload_image():
    if 'image' not in request.files:
        return jsonify({"status": "error"}), 400
    
    file = request.files['image']
    family = request.form.get('family')
    species = request.form.get('name')
    
    if file:
        filename = secure_filename(f"user_{int(time.time())}_{file.filename}")
        save_path = os.path.join(IMG_DIR, filename)
        file.save(save_path)
        
        # 更新 DB
        db = load_db()
        for sp in db.get(family, []):
            if sp['name'] == species:
                sp['images'].append(f"images/{filename}")
                save_db(db)
                break
        return jsonify({"status": "success", "path": f"images/{filename}"})

@app.route('/images/<path:filename>')
def custom_static(filename):
    return send_from_directory(IMG_DIR, filename)

if __name__ == '__main__':
    import time
    app.run(host='0.0.0.0', port=5000, debug=True)
