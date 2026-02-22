import json
import urllib.request
import time
import os
import shutil
import random
import sys
from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS

# ==============================================================================
# ⚙️ CONFIGURATION
# ==============================================================================

# 1. Path to your ComfyUI Installation
COMFY_ROOT = r"C:\COMFYUI\ComfyUI_windows_portable\ComfyUI"

# 2. Path to your Background Library
BG_LIBRARY_PATH = r"G:\My Drive\IG_FYP\A1502\Background_Library"

# 3. Path to your Workflow JSON file
WORKFLOW_FILE = r"C:\Users\91876\OneDrive\Documents\FYP_Part_1\Backend\API_Ad_fimg_workflow.json"

# 4. CUSTOM OUTPUT FOLDER
CUSTOM_OUTPUT_DIR = r"C:\Users\91876\OneDrive\Documents\FYP_Part_1\Gen_Ad_Images"

# ==============================================================================

app = Flask(__name__)
CORS(app)  # Enable Cross-Origin Resource Sharing for Angular

class AdComposer:
    def __init__(self, comfy_root_dir, bg_library_path, workflow_file, custom_output_dir, server_address="127.0.0.1:8188"):
        self.server_address = server_address
        self.workflow_file = workflow_file
        self.bg_library_path = bg_library_path
        self.custom_output_dir = custom_output_dir
        
        self.comfy_input_dir = os.path.join(comfy_root_dir, "input")
        self.comfy_output_dir = os.path.join(comfy_root_dir, "output")

        # Validation
        if not os.path.exists(self.comfy_input_dir):
            print(f"❌ Error: ComfyUI Input folder not found at: {self.comfy_input_dir}")
        if not os.path.exists(self.bg_library_path):
            print(f"❌ Error: Background Library not found at: {self.bg_library_path}")
        if not os.path.exists(self.workflow_file):
            print(f"❌ Error: Workflow JSON file not found at: {self.workflow_file}")

        os.makedirs(self.custom_output_dir, exist_ok=True)
        print(f"✅ AdComposer Initialized. Output: {self.custom_output_dir}")

    def _search_background(self, keyword):
        print(f"🔍 Scanning library for '{keyword}'...")
        try:
            all_files = [f for f in os.listdir(self.bg_library_path) if f.lower().endswith(('.png', '.jpg', '.jpeg'))]
        except Exception as e:
            print(f"❌ Error reading folder: {e}")
            return None

        # Simple keyword matching
        matches = [f for f in all_files if keyword.lower() in f.lower()]
        
        if not matches:
            print(f"⚠️ No background found matching '{keyword}'. Picking random.")
            return os.path.join(self.bg_library_path, random.choice(all_files)) if all_files else None
        
        selected = random.choice(matches)
        print(f"✅ Found background: {selected}")
        return os.path.join(self.bg_library_path, selected)

    def _copy_to_comfy(self, source_path, target_filename):
        destination = os.path.join(self.comfy_input_dir, target_filename)
        try:
            shutil.copy(source_path, destination)
            return target_filename
        except Exception as e:
            print(f"❌ Error copying file: {e}")
            return None

    def _move_to_custom_folder(self, original_path):
        filename = os.path.basename(original_path)
        timestamp = int(time.time())
        new_filename = f"Ad_{timestamp}_{filename}"
        destination = os.path.join(self.custom_output_dir, new_filename)
        try:
            shutil.move(original_path, destination)
            print(f"📦 Moved to: {destination}")
            return new_filename # Return just the filename for URL generation
        except Exception as e:
            print(f"❌ Error moving file: {e}")
            return None

    def compose_ad(self, product_path, title_text, subtitle_text, bg_keyword):
        # 1. Prepare Images
        product_filename = "current_product.png"
        bg_filename = "current_bg.png"
        
        self._copy_to_comfy(product_path, product_filename)
        
        bg_source_path = self._search_background(bg_keyword)
        if bg_source_path:
            self._copy_to_comfy(bg_source_path, bg_filename)
        else:
            print("❌ No background available")
            return None

        # 2. Load & Update Workflow
        with open(self.workflow_file, 'r', encoding='utf-8') as f:
            workflow = json.load(f)
        
        if "1" in workflow: workflow["1"]["inputs"]["image"] = product_filename
        if "100" in workflow: workflow["100"]["inputs"]["image"] = bg_filename
        if "950" in workflow: workflow["950"]["inputs"]["text"] = title_text
        if "951" in workflow: workflow["951"]["inputs"]["text"] = subtitle_text

        # 3. Queue Job
        print(f"🚀 Sending to ComfyUI...")
        req_data = json.dumps({"prompt": workflow}).encode('utf-8')
        try:
            req = urllib.request.Request(f"http://{self.server_address}/prompt", data=req_data)
            urllib.request.urlopen(req)
        except Exception as e:
            print(f"❌ ComfyUI Connection Failed: {e}")
            return None

        # 4. Wait & Move
        generated_image_path = self._wait_for_image()
        if generated_image_path:
            return self._move_to_custom_folder(generated_image_path)
        return None

    def _wait_for_image(self, timeout=180):
        print("⏳ Waiting for generation...", end="", flush=True)
        start_time = time.time()
        while (time.time() - start_time) < timeout:
            files = [os.path.join(self.comfy_output_dir, f) for f in os.listdir(self.comfy_output_dir) if f.startswith("Final_Ad_")]
            if files:
                newest_file = max(files, key=os.path.getctime)
                if os.path.getctime(newest_file) > start_time:
                    print(f"\n✨ Generation Complete.")
                    return newest_file
            time.sleep(1)
            print(".", end="", flush=True)
        return None

# Initialize Composer
composer = AdComposer(COMFY_ROOT, BG_LIBRARY_PATH, WORKFLOW_FILE, CUSTOM_OUTPUT_DIR)

# --- FLASK ROUTES ---

@app.route('/generate', methods=['POST'])
def generate():
    try:
        # 1. Get Form Data
        title = request.form.get('brandName', 'Brand')
        subtitle = request.form.get('productName', 'Product')
        keyword = request.form.get('vibe', 'Luxury')
        
        if 'productImage' not in request.files:
            return jsonify({"error": "No image uploaded"}), 400
            
        file = request.files['productImage']
        
        # 2. Save Temp Product Image
        temp_path = os.path.join(os.getcwd(), "temp_upload.png")
        file.save(temp_path)

        # 3. Run Logic
        filename = composer.compose_ad(temp_path, title, subtitle, keyword)

        if filename:
            # Return the URL where Angular can fetch the image
            image_url = f"http://127.0.0.1:5000/images/{filename}"
            return jsonify({"imageUrl": image_url, "status": "success"})
        else:
            return jsonify({"error": "Generation failed"}), 500

    except Exception as e:
        print(e)
        return jsonify({"error": str(e)}), 500

@app.route('/images/<path:filename>')
def serve_image(filename):
    """Serves the generated images from the custom folder"""
    return send_from_directory(CUSTOM_OUTPUT_DIR, filename)

if __name__ == "__main__":
    print("🌍 Backend running on http://127.0.0.1:5000")
    app.run(port=5000, debug=True)