# app.py (TOP of file)
import eventlet
eventlet.monkey_patch()   # MUST be first

from flask import Flask
from flask_cors import CORS
from config import SECRET_KEY
from sockets import socketio
from routes import bp as api_bp

def create_app():
    app = Flask(__name__)
    app.config["SECRET_KEY"] = SECRET_KEY
    CORS(app, resources={r"/*": {"origins": "*"}})
    app.register_blueprint(api_bp)
    socketio.init_app(app, async_mode="eventlet")  # explicit
    return app

app = create_app()

if __name__ == "__main__":
    socketio.run(app, host="0.0.0.0", port=5000)
