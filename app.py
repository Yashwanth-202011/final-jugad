import os
import subprocess
import uuid
from flask import Flask, render_template, request, jsonify, send_from_directory
from werkzeug.utils import secure_filename
import converter

app = Flask(__name__)

# Configuration
BASE_DIR = os.path.abspath(os.path.dirname(__file__))
WORKSPACE_DIR = BASE_DIR
UPLOAD_FOLDER = os.path.join(WORKSPACE_DIR, 'images')
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB

# Ensure upload folder exists
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/set-workspace', methods=['POST'])
def set_workspace():
    global WORKSPACE_DIR, UPLOAD_FOLDER
    data = request.json
    path = data.get('path')
    if path and os.path.exists(path):
        WORKSPACE_DIR = os.path.abspath(path)
        UPLOAD_FOLDER = os.path.join(WORKSPACE_DIR, 'images')
        os.makedirs(UPLOAD_FOLDER, exist_ok=True)
        app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
        return jsonify({"status": "success", "workspace": WORKSPACE_DIR})
    return jsonify({"status": "error", "message": "Invalid path"}), 400

@app.route('/search-ollama', methods=['GET'])
def search_ollama():
    """Search for ollama.exe in common locations and PATH."""
    search_paths = [
        os.environ.get('LOCALAPPDATA', ''),
        os.environ.get('ProgramFiles', ''),
        os.environ.get('ProgramFiles(x86)', ''),
        os.path.join(os.environ.get('USERPROFILE', ''), 'AppData', 'Local', 'Ollama')
    ]
    
    # Check PATH first
    import shutil
    path_exe = shutil.which("ollama")
    if path_exe:
        return jsonify({"status": "success", "path": path_exe})

    # Deep search in common folders
    for base in search_paths:
        if not base: continue
        for root, dirs, files in os.walk(base):
            if "ollama.exe" in files:
                full_path = os.path.join(root, "ollama.exe")
                return jsonify({"status": "success", "path": full_path})
            # Limit depth for performance
            if root.count(os.sep) - base.count(os.sep) > 2:
                del dirs[:]
                
    return jsonify({"status": "error", "message": "Ollama not found. Please install it from ollama.com"})

@app.route('/check-ollama', methods=['GET'])
def check_ollama():
    """Check if Ollama is running and model is present."""
    try:
        # Check if service is up
        response = requests.get("http://localhost:11434/api/tags", timeout=2)
        if response.status_code == 200:
            models = response.json().get('models', [])
            has_model = any(m['name'].startswith('qwen2.5:0.5b') for m in models)
            return jsonify({
                "status": "success", 
                "service": "running", 
                "model_ready": has_model
            })
    except:
        pass
    return jsonify({"status": "success", "service": "not_running", "model_ready": False})

@app.route('/install-ollama')
def install_ollama():
    """Stream 'ollama pull' progress to frontend."""
    def generate():
        cmd = ["ollama", "pull", "qwen2.5:0.5b"]
        process = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
        
        for line in process.stdout:
            # Ollama pull output often contains progress strings like "pulling [====> ] 50%"
            # Simple heuristic to extract percentage if possible
            if "%" in line:
                yield f"data: {line.strip()}\n\n"
            else:
                yield f"data: {line.strip()}\n\n"
        
        process.wait()
        yield "data: COMPLETED\n\n"

    return Flask.response_class(generate(), mimetype='text/event-stream')

@app.route('/start-ollama', methods=['POST'])
def start_ollama():
    data = request.json
    ollama_path = data.get('path', '')
    
    try:
        if ollama_path and os.path.isfile(ollama_path):
            # If path points to exe, use its directory
            cmd = f'start "" "{ollama_path}"'
        else:
            cmd = 'start ollama app' # Fallback for Windows shortcut
            
        subprocess.Popen(cmd, shell=True)
        return jsonify({"status": "success", "message": "Ollama starting..."})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

@app.route('/upload-image', methods=['POST'])
def upload_image():
    if 'file' not in request.files:
        return jsonify({"status": "error", "message": "No file part"}), 400
    
    file = request.files['file']
    custom_name = request.form.get('custom_name', '').strip()
    
    if file.filename == '':
        return jsonify({"status": "error", "message": "No selected file"}), 400
    
    if file:
        ext = os.path.splitext(file.filename)[1]
        if custom_name:
            filename = secure_filename(custom_name) + ext
        else:
            filename = str(uuid.uuid4())[:8] + ext
            
        file_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        file.save(file_path)
        
        # Return the relative path for the JSON
        rel_path = os.path.join('images', filename)
        return jsonify({"status": "success", "filename": filename, "path": rel_path})

@app.route('/convert', methods=['POST'])
def convert():
    data = request.json
    text = data.get('text', '')
    use_ai = data.get('use_ai', False)
    image_paths = data.get('images', [])
    
    # Temporarily set converter's image_paths
    converter.image_paths = image_paths
    
    result = converter.text_to_json(text, use_ai=use_ai)
    return jsonify(result)

@app.route('/pdf/<path:filename>')
def serve_pdf(filename):
    # This is a bit unsafe for production but works for local tool
    # Need to handle absolute paths or relative to workspace
    directory = os.path.dirname(filename)
    basename = os.path.basename(filename)
    if not directory:
        directory = WORKSPACE_DIR
    return send_from_directory(directory, basename)

@app.route('/images/<path:filename>')
def serve_image(filename):
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)

if __name__ == '__main__':
    app.run(debug=True, port=5000)
