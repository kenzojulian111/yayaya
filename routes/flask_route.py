@app.route('/')
def index():
    return render_template('index.html', success_message=None)

@app.route('/tampilkan_data')
def tampilkan_data():
    cur = mysql.connection.cursor()
    cur.execute("SELECT * FROM nama_tabel")
    data = cur.fetchall()
    cur.close()
    # It seems like this route is intended to display data as a plain text file,
    # based on the template name 'tampil_data.txt'. If this is not the case,
    # the template name should be changed to an HTML file.
    return render_template('tampil_data.txt', data=data)

@app.route('/control', methods=['POST'])
def control():
    command_text = request.form.get('command', '').strip()
    if not command_text:
        # Consider using flash messages for better user experience
        return render_template('index.html', success_message="Perintah kosong tidak dapat dieksekusi.", error=True)
    # Assuming recognize_text and execute_command are defined elsewhere
    doc = recognize_text(command_text)
    execute_command(doc)
    # Consider using flash messages for better user experience
    return render_template('index.html', success_message="Perintah berhasil dieksekusi.")

@app.route('/chat', methods=['POST'])
def chat():
    user_input = request.json.get("message", "").strip()
    if not user_input:
        # Return a JSON response for API endpoints
        return {"response": "Pesan kosong tidak dapat diproses."}
    
    # Ensure that chat_with_gpt handles potential API key issues
    api_key = os.getenv("OPENAI_API_KEY") 
    response = chat_with_gpt(user_input, api_key)
    # Return a JSON response for API endpoints
    return {"response": response}

@app.route('/api/control', methods=['POST'])
@jwt_required() # Ensure that jwt_required is correctly implemented and imported
def api_control():
    command_text = request.json.get('command', '')
    if command_text:
        # Assuming execute_command is defined elsewhere
        execute_command(command_text)
        # Return a JSON response for API endpoints
        return {"status": "success", "message": "Perintah dijalankan."}, 200
    else:
        # Return a JSON response for API endpoints
        return {"status": "error", "message": "Perintah tidak valid."}, 400
