# ============================================================
# app.py — Flask 主入口
# 船舶静力学课程设计自动计算系统
# 武汉理工大学 船舶与海洋工程学院
# ============================================================

from flask import Flask, render_template, request, jsonify, send_file
from flask_cors import CORS
import os
import sys
import traceback
import zipfile
import io
from datetime import datetime

# ============================================================
# Railway 部署修复：确保 core 模块可被导入
# ============================================================
current_dir = os.path.dirname(os.path.abspath(__file__))
if current_dir not in sys.path:
    sys.path.insert(0, current_dir)

# ============================================================
# 导入所有核心模块（带错误处理）
# ============================================================
_import_errors = []

try:
    # 阶段1 模块
    from core import calculator as calculator_module
    from core import exporter as exporter_module

    # 阶段2 模块
    from core import excel_parser as excel_parser_module
    from core import template_generator as template_generator_module

    # 阶段3 模块
    from core import hydrostatics_full as hydrostatics_full_module
    from core import exporter_full as exporter_full_module

    # 阶段4 模块
    from core import bonjean as bonjean_module
    from core import plotter as plotter_module

    # 阶段5 模块
    from core import stability as stability_module
    from core import plotter_gz as plotter_gz_module

    # 阶段6 模块
    from core import loading_condition as loading_condition_module
    from core import floating_stability as floating_stability_module
    from core import stability_criteria as stability_criteria_module
    from core import loading_stability_analysis as loading_stability_analysis_module
    from core import export_stability_report as export_stability_report_module

    # 阶段7 模块
    from core import word_report_generator as word_report_generator_module
except ImportError as e:
    _import_errors.append(f"模块导入错误: {str(e)}")
    print(f"[ERROR] 导入失败: {e}")
    traceback.print_exc()

# ============================================================
# 创建 Flask 应用
# ============================================================
app = Flask(__name__)
CORS(app)
app.config["MAX_CONTENT_LENGTH"] = 50 * 1024 * 1024  # 最大上传 50MB

# 目录
OUTPUT_DIR = os.path.join(os.path.dirname(__file__), "outputs")
UPLOAD_DIR = os.path.join(os.path.dirname(__file__), "uploads")
os.makedirs(OUTPUT_DIR, exist_ok=True)
os.makedirs(UPLOAD_DIR, exist_ok=True)

# 预先生成模板文件
TEMPLATE_PATH = os.path.join(OUTPUT_DIR, "型值表模板.xlsx")


# ============================================================
# 阶段1 路由
# ============================================================

@app.route("/")
def index():
    return render_template("index.html")


@app.route("/calculate", methods=["POST"])
def calculate():
    try:
        data = request.json
        draft = float(data["draft"])
        stations = [float(x) for x in data["stations"]]
        half_breadths = [float(y) for y in data["half_breadths"]]
        result = calculator_module.calculate_hydrostatics(stations, half_breadths, draft)
        return jsonify({"success": True, "data": result})
    except Exception as e:
        return jsonify({"success": False, "msg": str(e)})


@app.route("/export_excel", methods=["POST"])
def export_excel():
    try:
        data = request.json
        calc_data = data["data"]
        stations = data["stations"]
        half_breadths = data["half_breadths"]
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"静水力计算_{timestamp}.xlsx"
        full_path = os.path.join(OUTPUT_DIR, filename)
        exporter_module.export_to_excel(calc_data, stations, half_breadths, full_path)
        return jsonify({"success": True, "filename": filename})
    except Exception as e:
        return jsonify({"success": False, "msg": str(e)})


@app.route("/download_excel/<filename>")
def download_excel(filename):
    file_path = os.path.join(OUTPUT_DIR, filename)
    if os.path.exists(file_path):
        return send_file(file_path, as_attachment=True)
    else:
        return jsonify({"success": False, "msg": "文件不存在"})


# ============================================================
# 阶段2 路由
# ============================================================

@app.route("/download_template")
def download_template():
    try:
        template_generator_module.generate_template(TEMPLATE_PATH, example=True)
        return send_file(TEMPLATE_PATH, as_attachment=True, download_name="型值表模板.xlsx")
    except Exception as e:
        return jsonify({"success": False, "msg": str(e)})


@app.route("/download_template_blank")
def download_template_blank():
    blank_path = os.path.join(OUTPUT_DIR, "型值表模板_空白.xlsx")
    try:
        template_generator_module.generate_template(blank_path, example=False)
        return send_file(blank_path, as_attachment=True, download_name="型值表模板_空白.xlsx")
    except Exception as e:
        return jsonify({"success": False, "msg": str(e)})


@app.route("/upload_offsets", methods=["POST"])
def upload_offsets():
    try:
        if "file" not in request.files:
            return jsonify({"success": False, "msg": "未上传文件"})
        file = request.files["file"]
        if file.filename == "":
            return jsonify({"success": False, "msg": "文件名为空"})
        upload_path = os.path.join(UPLOAD_DIR, "offsets_upload.xlsx")
        file.save(upload_path)
        parsed_data = excel_parser_module.parse_offsets_excel(upload_path)
        return jsonify({"success": True, "data": parsed_data})
    except Exception as e:
        return jsonify({"success": False, "msg": str(e)})


# ============================================================
# 阶段3 路由
# ============================================================

@app.route("/calc_table", methods=["POST"])
def calc_table():
    try:
        data = request.json
        start_draft = float(data["start_draft"])
        end_draft = float(data["end_draft"])
        step = float(data["step"])
        offsets_data = data["data"]
        hydrostatics_table = hydrostatics_full_module.calc_hydrostatics_table(
            offsets_data["stations"],
            offsets_data["waterlines"],
            offsets_data["offsets_matrix"],
            start_draft,
            end_draft,
            step
        )
        return jsonify({"success": True, "table": hydrostatics_table})
    except Exception as e:
        return jsonify({"success": False, "msg": str(e)})


@app.route("/export_table", methods=["POST"])
def export_table():
    try:
        data = request.json
        hydrostatics_table = data.get("table") or data.get("data")
        
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"全参数计算_{timestamp}.xlsx"
        full_path = os.path.join(OUTPUT_DIR, filename)
        exporter_full_module.export_hydrostatics_excel(hydrostatics_table, full_path)
        return jsonify({"success": True, "filename": filename})
    except Exception as e:
        return jsonify({"success": False, "msg": str(e)})


# ============================================================
# 阶段4 路由
# ============================================================

@app.route("/calc_bonjean", methods=["POST"])
def calc_bonjean():
    try:
        data = request.json
        offsets_data = data["data"]
        start_draft = float(data.get("start_draft", 2.0))
        end_draft = float(data.get("end_draft", 6.0))
        step = float(data.get("step", 0.5))
        bonjean_table = bonjean_module.calc_bonjean_table(
            offsets_data["stations"],
            offsets_data["waterlines"],
            offsets_data["offsets_matrix"],
            start_draft,
            end_draft,
            step
        )
        return jsonify({"success": True, "bonjean": bonjean_table})
    except Exception as e:
        return jsonify({"success": False, "msg": str(e)})


@app.route("/plot_hydrostatics", methods=["POST"])
def plot_hydrostatics_endpoint():
    try:
        data = request.json
        hydrostatics_table = data["data"]
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"静水力曲线_{timestamp}.png"
        full_path = os.path.join(OUTPUT_DIR, filename)
        plotter_module.plot_hydrostatics(hydrostatics_table, OUTPUT_DIR)
        return jsonify({"success": True, "filename": filename})
    except Exception as e:
        return jsonify({"success": False, "msg": str(e)})


@app.route("/plot_bonjean", methods=["POST"])
def plot_bonjean_endpoint():
    try:
        data = request.json
        bonjean_table = data["data"]
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"邦戎曲线_{timestamp}.png"
        plotter_module.plot_bonjean(bonjean_table, OUTPUT_DIR)
        return jsonify({"success": True, "filename": filename})
    except Exception as e:
        return jsonify({"success": False, "msg": str(e)})


@app.route("/preview_hydrostatics", methods=["POST"])
def preview_hydrostatics():
    try:
        data = request.json
        hydrostatics_table = data["data"]
        preview_base64 = plotter_module.plot_hydrostatics_preview(hydrostatics_table)
        return jsonify({"success": True, "image": preview_base64})
    except Exception as e:
        return jsonify({"success": False, "msg": str(e)})


@app.route("/preview_bonjean", methods=["POST"])
def preview_bonjean():
    try:
        data = request.json
        bonjean_table = data["data"]
        preview_base64 = plotter_module.plot_bonjean_preview(bonjean_table)
        return jsonify({"success": True, "image": preview_base64})
    except Exception as e:
        return jsonify({"success": False, "msg": str(e)})


@app.route("/download_plot/<filename>")
def download_plot(filename):
    file_path = os.path.join(OUTPUT_DIR, filename)
    if os.path.exists(file_path):
        return send_file(file_path, as_attachment=True)
    else:
        return jsonify({"success": False, "msg": "文件不存在"})


# ============================================================
# 阶段5 路由
# ============================================================

@app.route("/calc_gz", methods=["POST"])
def calc_gz():
    try:
        data = request.json
        draft = float(data["draft"])
        max_heel = float(data.get("max_heel", 90.0))
        step = float(data.get("step", 5.0))
        offsets_data = data["offsets_data"]
        hydrodata = data.get("hydrodata")
        KG = float(data.get("KG", 5.0))
        gz_curve = stability_module.calc_gz_curve(
            offsets_data,
            draft,
            KG,
            theta_step=step
        )
        return jsonify({"success": True, "data": gz_curve})
    except Exception as e:
        return jsonify({"success": False, "msg": str(e)})


@app.route("/plot_gz", methods=["POST"])
def plot_gz():
    try:
        data = request.json
        gz_result = data["gz_result"]
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"GZ曲线_{timestamp}.png"
        full_path = os.path.join(OUTPUT_DIR, filename)
        plotter_gz_module.plot_gz_curve(gz_result, OUTPUT_DIR)
        return jsonify({"success": True, "filename": filename})
    except Exception as e:
        return jsonify({"success": False, "msg": str(e)})


@app.route("/preview_gz", methods=["POST"])
def preview_gz():
    try:
        data = request.json
        gz_result = data["gz_result"]
        preview_base64 = plotter_gz_module.plot_gz_preview(gz_result)
        return jsonify({"success": True, "image": preview_base64})
    except Exception as e:
        return jsonify({"success": False, "msg": str(e)})


# ============================================================
# 阶段6 路由
# ============================================================

@app.route("/loading_conditions", methods=["GET"])
def get_loading_conditions():
    try:
        manager = loading_condition_module.LoadingConditionManager()
        conditions = manager.export_conditions()
        return jsonify({"success": True, "data": conditions})
    except Exception as e:
        return jsonify({"success": False, "msg": str(e)})


@app.route("/analyze_stability", methods=["POST"])
def analyze_stability():
    try:
        data = request.json
        offsets_data = data["offsets_data"]
        hydrostatics_table = data["hydrostatics_table"]
        KG = float(data.get("KG", 5.0))
        analysis = loading_stability_analysis_module.LoadingStabilityAnalysis(
            offsets_data,
            hydrostatics_table,
            stability_module.calc_gz_curve
        )
        results = analysis.analyze_all_standard_conditions()
        summary = analysis.get_judgment_summary()
        return jsonify({"success": True, "data": {"results": results, "summary": summary}})
    except Exception as e:
        return jsonify({"success": False, "msg": str(e)})


# ============================================================
# 阶段6 补充路由（前端API兼容层）
# ============================================================

@app.route("/list_loading_conditions", methods=["GET"])
def list_loading_conditions():
    """返回装载工况名称列表（供前端下拉菜单使用）"""
    try:
        manager = loading_condition_module.LoadingConditionManager()
        conditions = manager.export_conditions()
        return jsonify({
            "success": True,
            "conditions": conditions
        })
    except Exception as e:
        return jsonify({"success": False, "msg": str(e)})


@app.route("/get_loading_condition", methods=["POST"])
def get_loading_condition():
    """返回指定装载工况的详细信息"""
    try:
        data = request.json
        condition_name = data.get("condition_name")
        manager = loading_condition_module.LoadingConditionManager()
        condition = manager.get_condition(condition_name)
        if condition is None:
            return jsonify({"success": False, "msg": f"未找到工况: {condition_name}"})
        return jsonify({"success": True, "condition": condition.to_dict()})
    except Exception as e:
        return jsonify({"success": False, "msg": str(e)})


@app.route("/analyze_loading_condition", methods=["POST"])
def analyze_loading_condition():
    """分析单个装载工况（前端Step6专用）"""
    try:
        data = request.json
        offsets_data = data.get("offsets_data")
        hydrostatics_table = data.get("hydrostatics_table")
        condition_name = data.get("condition_name")

        # 执行稳性分析
        analysis = loading_stability_analysis_module.LoadingStabilityAnalysis(
            offsets_data,
            hydrostatics_table,
            stability_module.calc_gz_curve
        )
        analysis_result = analysis.analyze_condition(condition_name)
        judgment_result = analysis.judgment_results.get(condition_name, {})

        return jsonify({"success": True, "analysis": analysis_result, "judgment": judgment_result})
    except Exception as e:
        return jsonify({"success": False, "msg": str(e)})


@app.route("/analyze_all_loading_conditions", methods=["POST"])
def analyze_all_loading_conditions():
    """分析全部4种标准装载工况"""
    try:
        data = request.json
        offsets_data = data.get("offsets_data")
        hydrostatics_table = data.get("hydrostatics_table")

        analysis = loading_stability_analysis_module.LoadingStabilityAnalysis(
            offsets_data,
            hydrostatics_table,
            stability_module.calc_gz_curve
        )
        analysis.analyze_all_standard_conditions()
        
        # 构建返回格式：每个工况包含 analysis 和 judgment
        results = {}
        for condition_name in ['满载出港', '满载到港', '压载出港', '压载到港']:
            results[condition_name] = {
                'analysis': analysis.analysis_results.get(condition_name, {}),
                'judgment': analysis.judgment_results.get(condition_name, {})
            }
        
        summary = analysis.get_judgment_summary()

        return jsonify({"success": True, "results": results, "summary": summary})
    except Exception as e:
        return jsonify({"success": False, "msg": str(e)})


@app.route("/export_stability_report", methods=["POST"])
def export_stability_report():
    """导出单个工况稳性报告Excel"""
    try:
        data = request.json
        condition_name = data.get("condition_name", "unknown")
        analysis = data.get("analysis", {})
        judgment = data.get("judgment", {})

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"稳性校核_{condition_name}_{timestamp}.xlsx"
        full_path = os.path.join(OUTPUT_DIR, filename)

        exporter = export_stability_report_module.StabilityReportExporter()
        exporter.create_single_condition_report(
            condition_name, analysis, judgment, full_path
        )

        return jsonify({"success": True, "filename": filename, "download_url": f"/download_report/{filename}"})
    except Exception as e:
        return jsonify({"success": False, "msg": str(e)})


@app.route("/export_all_conditions_report", methods=["POST"])
def export_all_conditions_report():
    """导出全部工况稳性报告Excel"""
    try:
        data = request.json
        results = data.get("results", {})

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"全工况稳性校核报告_{timestamp}.xlsx"
        full_path = os.path.join(OUTPUT_DIR, filename)

        exporter = export_stability_report_module.StabilityReportExporter()
        exporter.create_all_conditions_report(results, full_path)

        return jsonify({"success": True, "filename": filename, "download_url": f"/download_report/{filename}"})
    except Exception as e:
        return jsonify({"success": False, "msg": str(e)})


# ============================================================
# 阶段4 补充路由（前端API兼容层）
# ============================================================

@app.route("/export_hydrostatics", methods=["POST"])
def export_hydrostatics():
    """导出静水力计算表Excel（前端别名，等同于/export_table）"""
    try:
        data = request.json
        hydrostatics_table = data.get("table")  # 前端发送的key是"table"
        if hydrostatics_table is None:
            hydrostatics_table = data.get("data")
        
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"全参数计算_{timestamp}.xlsx"
        full_path = os.path.join(OUTPUT_DIR, filename)
        exporter_full_module.export_hydrostatics_excel(hydrostatics_table, full_path)
        return jsonify({"success": True, "filename": filename})
    except Exception as e:
        return jsonify({"success": False, "msg": str(e)})


@app.route("/export_plots", methods=["POST"])
def export_plots():
    """导出高清曲线图ZIP（PNG+SVG）"""
    try:
        data = request.json
        table = data.get("table")
        bonjean = data.get("bonjean")
        ship_name = data.get("ship_name", "船舶")
        formats = data.get("formats", ["png"])

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        zip_filename = f"曲线图_{timestamp}.zip"
        zip_path = os.path.join(OUTPUT_DIR, zip_filename)

        # 生成静水力曲线
        if table:
            try:
                hydro_path = os.path.join(OUTPUT_DIR, f"静水力曲线_{timestamp}.png")
                plotter_module.plot_hydrostatics(table, OUTPUT_DIR)
            except Exception:
                pass

        # 生成邦戎曲线
        if bonjean:
            try:
                bonjean_path = os.path.join(OUTPUT_DIR, f"邦戎曲线_{timestamp}.png")
                plotter_module.plot_bonjean(bonjean, OUTPUT_DIR)
            except Exception:
                pass

        # 创建ZIP文件
        with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zf:
            for fmt in formats:
                for pattern, label in [("静水力曲线", "静水力曲线"), ("邦戎曲线", "邦戎曲线")]:
                    for ext in ["png", "svg"] if "svg" in formats else ["png"]:
                        src = os.path.join(OUTPUT_DIR, f"{pattern}_{timestamp}.{ext}")
                        if os.path.exists(src):
                            zf.write(src, f"{label}.{ext}")

            # 如果没有生成任何文件，添加一个说明文件
            if len(zf.namelist()) == 0:
                zf.writestr("说明.txt", "曲线图生成失败，请检查数据是否完整。")

        return send_file(zip_path, as_attachment=True, download_name=zip_filename)
    except Exception as e:
        return jsonify({"success": False, "msg": str(e)})


# ============================================================
# 阶段7 路由（Word报告）
# ============================================================

@app.route("/generate_report", methods=["POST"])
def generate_report():
    try:
        data = request.json
        report_data = data.get("report_data", {})
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"课程设计报告_{timestamp}.docx"
        full_path = os.path.join(OUTPUT_DIR, filename)
        generator = word_report_generator_module.CourseDesignReportGenerator()
        generator.generate(report_data, full_path)
        return jsonify({"success": True, "filename": filename})
    except Exception as e:
        return jsonify({"success": False, "msg": str(e)})


@app.route("/generate_word_report", methods=["POST"])
def generate_word_report():
    """生成Word报告（前端别名，等同于/generate_report）"""
    try:
        data = request.json
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"课程设计报告_{timestamp}.docx"
        full_path = os.path.join(OUTPUT_DIR, filename)

        # 构建report_data（适配前端发送的格式）
        report_data = {
            "user_info": data.get("user_info", {}),
            "ship_data": data.get("ship_data", {}),
            "hydrostatics_result": data.get("hydrostatics_result", {}),
            "bonjean_result": data.get("bonjean_result", {}),
            "stability_results": data.get("stability_results", {}),
        }

        generator = word_report_generator_module.CourseDesignReportGenerator()
        generator.generate(report_data, full_path)
        return jsonify({"success": True, "filename": filename, "download_url": f"/download_report/{filename}"})
    except Exception as e:
        return jsonify({"success": False, "msg": str(e)})


@app.route("/download_report/<filename>")
def download_report(filename):
    file_path = os.path.join(OUTPUT_DIR, filename)
    if os.path.exists(file_path):
        return send_file(file_path, as_attachment=True)
    else:
        return jsonify({"success": False, "msg": "文件不存在"})


# ============================================================
# 健康检查
# ============================================================

@app.route("/health")
def health():
    return jsonify({
        "status": "ok",
        "import_errors": _import_errors if _import_errors else None
    })
