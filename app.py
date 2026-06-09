from flask import Flask, render_template, Response, jsonify, request
from camera import VideoCamera
from database import init_db, save_user, get_today_attendance

app = Flask(__name__)

# Initialize DB
init_db()

# Global camera instance
camera = None

def get_camera():
    global camera
    if camera is None:
        camera = VideoCamera()
    return camera

def gen(camera, mode="recognize"):
    while True:
        frame = camera.get_frame(mode=mode)
        if frame is not None:
            yield (b'--frame\r\n'
                   b'Content-Type: image/jpeg\r\n\r\n' + frame + b'\r\n\r\n')

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/register')
def register():
    return render_template('register.html')

@app.route('/video_feed')
def video_feed():
    mode = request.args.get('mode', 'recognize')
    return Response(gen(get_camera(), mode=mode),
                    mimetype='multipart/x-mixed-replace; boundary=frame')

@app.route('/api/attendance')
def api_attendance():
    data = get_today_attendance()
    return jsonify(data)

@app.route('/api/register', methods=['POST'])
def api_register():
    data = request.json
    name = data.get('name')
    if not name:
        return jsonify({"success": False, "message": "Name is required"}), 400
        
    cam = get_camera()
    success, result = cam.capture_and_register(name)
    
    if success:
        # result is the pickled encoding
        if save_user(name, result):
            cam.load_users() # reload encodings in camera
            return jsonify({"success": True, "message": f"Successfully registered {name}"})
        else:
            return jsonify({"success": False, "message": "User already exists"}), 400
    else:
        # result is the error message
        return jsonify({"success": False, "message": result}), 400

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True, threaded=True)
