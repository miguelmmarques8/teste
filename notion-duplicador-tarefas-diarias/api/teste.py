from flask import Flask, jsonify

app = Flask(__name__)

@app.route("/")
def teste():
    return jsonify({"status": "ok", "message": "O Vercel está funcionando!"})
