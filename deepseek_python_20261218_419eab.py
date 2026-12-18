@app.get("/.well-known/assetlink.json")
def assetlink():
    return FileResponse("static/.well-known/assetlink.json",
                        media_type="application/json")