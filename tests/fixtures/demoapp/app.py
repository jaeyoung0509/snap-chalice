from chalice.app import Chalice

app = Chalice(app_name="demoapp")


@app.route("/")
def index():
    return {"hello": "world"}
