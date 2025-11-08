import fitz  # PyMuPDF
import os
from flask import Flask, request, send_file, render_template_string
from werkzeug.utils import secure_filename
import tempfile
import zipfile

app = Flask(__name__)
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max

ALLOWED_EXTENSIONS = {'pdf'}

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

A4_WIDTH, A4_HEIGHT = fitz.paper_size("a4")  # (595.0, 842.0)

# 通用：按指定方式拆分单页，生成两页 A4，并添加到 new_doc
def process_page(page, new_doc, mode):
    rect = page.rect
    width, height = rect.width, rect.height

    if mode == "horizontal":  # 假定是横向 → 垂直切半 → 上下两页 A4
        mid_y = height / 2

        # 上半
        upper = fitz.Rect(0, 0, width, mid_y)
        p1 = new_doc.new_page(width=A4_WIDTH, height=A4_HEIGHT)
        p1.show_pdf_page(p1.rect, page.parent, page.number, clip=upper)

        # 下半
        lower = fitz.Rect(0, mid_y, width, height)
        p2 = new_doc.new_page(width=A4_WIDTH, height=A4_HEIGHT)
        p2.show_pdf_page(p2.rect, page.parent, page.number, clip=lower)

    elif mode == "vertical":  # 假定是纵向 → 水平切半 → 左右两页 A4
        mid_x = width / 2

        # 左半
        left = fitz.Rect(0, 0, mid_x, height)
        p1 = new_doc.new_page(width=A4_WIDTH, height=A4_HEIGHT)
        p1.show_pdf_page(p1.rect, page.parent, page.number, clip=left)

        # 右半
        right = fitz.Rect(mid_x, 0, width, height)
        p2 = new_doc.new_page(width=A4_WIDTH, height=A4_HEIGHT)
        p2.show_pdf_page(p2.rect, page.parent, page.number, clip=right)

def split_pdf(input_pdf_path, output_pdf_path, mode):
    doc = fitz.open(input_pdf_path)
    new_doc = fitz.open()
    for page_number in range(len(doc)):
        page = doc.load_page(page_number)
        process_page(page, new_doc, mode)
    new_doc.save(output_pdf_path)
    new_doc.close()
    doc.close()

@app.route('/', methods=['GET', 'POST'])
def index():
    if request.method == 'POST':
        if 'file' not in request.files:
            return "没有选择文件"
        file = request.files['file']
        if file.filename == '':
            return "没有选择文件"
        if not (file and allowed_file(file.filename)):
            return "请上传 PDF 文件"

        filename = secure_filename(file.filename)
        input_path = os.path.join(tempfile.gettempdir(), filename)

        file.save(input_path)

        # 生成两个不同模式的拆分 PDF
        output1_path = os.path.join(tempfile.gettempdir(), "split_horizontal.pdf")
        output2_path = os.path.join(tempfile.gettempdir(), "split_vertical.pdf")

        split_pdf(input_path, output1_path, mode="horizontal")  # 假定横向 → 上下拆分
        split_pdf(input_path, output2_path, mode="vertical")   # 假定纵向 → 左右拆分

        # 打包成 zip 提供下载
        zip_path = os.path.join(tempfile.gettempdir(), "split_results.zip")
        with zipfile.ZipFile(zip_path, 'w') as zipf:
            zipf.write(output1_path, arcname="split_horizontal.pdf")
            zipf.write(output2_path, arcname="split_vertical.pdf")

        return send_file(
            zip_path,
            as_attachment=True,
            download_name="split_a4_results.zip",
            mimetype='application/zip'
        )

    return '''
    <!doctype html>
    <html>
    <head>
        <title>PDF 智能拆分（上下/左右）</title>
        <meta charset="utf-8">
        <style>
            body { font-family: Arial; padding: 40px; background: #f4f4f9; }
            h2 { color: #333; }
            form { background: white; padding: 30px; border-radius: 8px; box-shadow: 0 2px 8px rgba(0,0,0,0.1); max-width: 400px; }
            input[type="file"] { margin: 10px 0; }
            input[type="submit"] { background: #007bff; color: white; padding: 10px 20px; border: none; border-radius: 4px; cursor: pointer; }
            input[type="submit"]:hover { background: #0056b3; }
        </style>
    </head>
    <body>
        <h2>🔀 PDF 智能拆分工具</h2>
        <p>上传 PDF，系统将生成两种拆分结果：<br>
           • 上下拆分（假定每页是横向）<br>
           • 左右拆分（假定每页是纵向）<br>
           您可下载 ZIP 包对比选择合适的版本。</p>
        <form method="post" enctype="multipart/form-data">
            <input type="file" name="file" accept=".pdf" required>
            <br><br>
            <input type="submit" value="🔁 上传并拆分">
        </form>
    </body>
    </html>
    '''

if __name__ == '__main__':
    app.run(debug=True)