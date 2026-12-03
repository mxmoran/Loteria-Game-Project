from flask import Flask, render_template

app = Flask(__name__)

@app.route("/", methods=["GET", "POST"])
def Login():
    return render_template("Login.html")

@app.route("/register", methods=["GET", "POST"])
def Register():
    return render_template("Register.html")

if __name__ == "__main__":
    app.run(debug=True)