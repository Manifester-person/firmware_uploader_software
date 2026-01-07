from flask import Flask, render_template, request, jsonify, send_file
import pandas as pd
import os
import glob
from werkzeug.utils import secure_filename
import re  # for matching Cell Vol-1, Cell Vol-2, etc.

app = Flask(__name__)
app.config['UPLOAD_FOLDER'] = 'uploads'
app.config['MAX_CONTENT_LENGTH'] = 50 * 1024 * 1024  # 50MB max

# create upload folder
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
ALLOWED_EXTENSIONS = {'csv'}


def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS


@app.route('/')
def index():
    return render_template('upload.html')


@app.route('/upload', methods=['POST'])
def upload_file():
    if 'file' not in request.files:
        return jsonify({'error': 'No file selected'}), 400

    file = request.files['file']
    if file.filename == '':
        return jsonify({'error': 'No selected file'}), 400

    if file and allowed_file(file.filename):
        filename = secure_filename(file.filename)
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        file.save(filepath)
        return jsonify({'success': True, 'filename': filename})

    return jsonify({'error': 'Invalid file type'}), 400


@app.route('/dashboard')
def dashboard():
    # take the latest uploaded CSV (or handle "no file" separately)
    csv_files = glob.glob(os.path.join(app.config['UPLOAD_FOLDER'], "*.csv"))
    batteries = {}

    if not csv_files:
        return render_template("dashboard.html", batteries=batteries)

    # for simplicity, use the most recent file
    latest_file = max(csv_files, key=os.path.getmtime)
    filename = os.path.basename(latest_file)

    try:
        df = pd.read_csv(latest_file, nrows=2000)
        df.columns = df.columns.str.strip()

        # drop Cell Vol-1, Cell Vol-2, ... columns
        cell_cols = [c for c in df.columns if re.match(r"Cell Vol-\d+", str(c))]
        df = df.drop(columns=cell_cols)

        # CHANGE THIS to your actual battery id column name in the CSV
        battery_col = "Battery_ID"

        if battery_col not in df.columns:
            # whole file = one battery
            bat_id = os.path.splitext(filename)[0]
            batteries[bat_id] = {
                "filename": filename,
                "data": df.to_dict("records"),
                "columns": df.columns.tolist()
            }
        else:
            # one CSV, multiple batteries: group by battery_col
            for bat_id, g in df.groupby(battery_col):
                # each battery gets its own tab
                batteries[str(bat_id)] = {
                    "filename": filename,
                    "data": g.to_dict("records"),
                    "columns": g.columns.tolist()
                }

    except Exception as e:
        print(f"Error reading {latest_file}: {e}")

    return render_template("dashboard.html", batteries=batteries)



@app.route('/download/<filename>')
def download_file(filename):
    return send_file(os.path.join(app.config['UPLOAD_FOLDER'], filename), as_attachment=True)


if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)
