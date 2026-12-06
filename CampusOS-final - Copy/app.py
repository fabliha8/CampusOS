
import sqlite3

from flask import Flask, render_template, jsonify, request

from database import get_db_connection, init_db

from modules.allocation import allocate_blocks
from modules.scheduling import run_scheduling
from modules.block_mapping import map_blocks_to_cylinders

from modules.students import (
    get_all_students,
    create_student,
    update_student,
    delete_student
)

from modules.courses import (
    get_all_courses,
    create_course,
    update_course,
    delete_course,
    get_course_by_id,
    enroll_student,
    get_course_students,
    get_student_courses
)

from modules.filesystem import (
    get_student_root_directories,
    get_directory_contents,
    get_filesystem_summary,
    create_file,
    get_file_details,
    delete_file
)


app = Flask(__name__)


# ========================================
# WEBSITE PAGES
# ========================================

@app.route("/")
def dashboard():
    # Render current database values on every page load. The dashboard is not
    # a static mock-up: its cards are backed by the same SQLite data as the modules.
    return render_template(
        "dashboard.html",
        active_page="dashboard",
        dashboard_stats=_dashboard_snapshot()
    )


@app.route("/students")
def students():
    return render_template(
        "students/index.html",
        active_page="students"
    )


@app.route("/filesystem")
def filesystem():
    return render_template(
        "filesystem/index.html",
        active_page="filesystem"
    )


@app.route("/scheduling")
def scheduling():
    return render_template(
        "scheduling/index.html",
        active_page="scheduling"
    )


@app.route("/visualization")
def visualization():
    return render_template(
        "visualization/index.html",
        active_page="visualization"
    )


@app.route("/analytics")
def analytics():
    return render_template(
        "analytics/index.html",
        active_page="analytics"
    )


@app.route("/cache")
def cache():
    return render_template(
        "cache/index.html",
        active_page="cache"
    )


@app.route("/courses")
def courses():
    return render_template(
        "courses/index.html",
        active_page="courses"
    )


# ========================================
# API HEALTH
# ========================================

@app.route("/api/status")
@app.route("/api/health")
def api_status():
    return jsonify({
        "success": True,
        "project": "CampusOS",
        "status": "running"
    }), 200


# ========================================
# STUDENT API
# ========================================

def validate_student_data(data):

    if not isinstance(data, dict):
        return None, "Request body must be a JSON object."

    student_code = str(
        data.get("student_code") or ""
    ).strip()

    full_name = str(
        data.get("full_name") or ""
    ).strip()

    email = str(
        data.get("email") or ""
    ).strip() or None

    if not student_code:
        return None, "Student ID is required."

    if not full_name:
        return None, "Student name is required."

    if email and (
        "@" not in email
        or "." not in email.split("@")[-1]
    ):
        return None, "Please enter a valid email address."

    return {
        "student_code": student_code,
        "full_name": full_name,
        "email": email
    }, None


@app.route("/api/students", methods=["GET"])
def api_get_students():

    return jsonify({
        "success": True,
        "students": get_all_students()
    }), 200


@app.route("/api/students", methods=["POST"])
def api_create_student():

    data, error = validate_student_data(
        request.get_json(silent=True)
    )

    if error:
        return jsonify({
            "success": False,
            "message": error
        }), 400

    try:
        student = create_student(**data)

        return jsonify({
            "success": True,
            "message": "Student added successfully.",
            "student": student
        }), 201

    except sqlite3.IntegrityError:

        return jsonify({
            "success": False,
            "message": "Student ID or email already exists."
        }), 409


@app.route("/api/students/<int:student_id>", methods=["PUT"])
def api_update_student(student_id):

    data, error = validate_student_data(
        request.get_json(silent=True)
    )

    if error:
        return jsonify({
            "success": False,
            "message": error
        }), 400

    try:
        student = update_student(
            student_id,
            **data
        )

        if student is None:
            return jsonify({
                "success": False,
                "message": "Student not found."
            }), 404

        return jsonify({
            "success": True,
            "message": "Student updated successfully.",
            "student": student
        }), 200

    except sqlite3.IntegrityError:

        return jsonify({
            "success": False,
            "message": "Student ID or email already exists."
        }), 409


@app.route("/api/students/<int:student_id>", methods=["DELETE"])
def api_delete_student(student_id):

    try:
        deleted = delete_student(student_id)

        if not deleted:
            return jsonify({
                "success": False,
                "message": "Student not found."
            }), 404

        return jsonify({
            "success": True,
            "message": "Student deleted successfully."
        }), 200

    except sqlite3.IntegrityError:

        return jsonify({
            "success": False,
            "message": (
                "Cannot delete this student because "
                "related academic records exist."
            )
        }), 409


# ========================================
# COURSE API
# ========================================

@app.route("/api/courses", methods=["GET"])
def api_get_courses():

    return jsonify({
        "success": True,
        "courses": get_all_courses()
    }), 200


@app.route("/api/courses", methods=["POST"])
def api_create_course():

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({
            "success": False,
            "message": "Invalid JSON request."
        }), 400

    course_code = str(
        data.get("course_code") or ""
    ).strip()

    course_name = str(
        data.get("course_name") or ""
    ).strip()

    if not course_code or not course_name:
        return jsonify({
            "success": False,
            "message": "Course code and name are required."
        }), 400

    try:
        course = create_course(
            course_code,
            course_name
        )

        return jsonify({
            "success": True,
            "message": "Course added successfully.",
            "course": course
        }), 201

    except sqlite3.IntegrityError:

        return jsonify({
            "success": False,
            "message": "Course code already exists."
        }), 409


@app.route("/api/courses/<int:course_id>", methods=["PUT"])
def api_update_course(course_id):

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({
            "success": False,
            "message": "Invalid JSON request."
        }), 400

    course_code = str(
        data.get("course_code") or ""
    ).strip()

    course_name = str(
        data.get("course_name") or ""
    ).strip()

    if not course_code or not course_name:
        return jsonify({
            "success": False,
            "message": "Course code and name are required."
        }), 400

    try:
        course = update_course(
            course_id,
            course_code,
            course_name
        )

        if course is None:
            return jsonify({
                "success": False,
                "message": "Course not found."
            }), 404

        return jsonify({
            "success": True,
            "message": "Course updated successfully.",
            "course": course
        }), 200

    except sqlite3.IntegrityError:

        return jsonify({
            "success": False,
            "message": "Course code already exists."
        }), 409


@app.route("/api/courses/<int:course_id>", methods=["DELETE"])
def api_delete_course(course_id):

    try:
        deleted = delete_course(course_id)

        if not deleted:
            return jsonify({
                "success": False,
                "message": "Course not found."
            }), 404

        return jsonify({
            "success": True,
            "message": "Course deleted successfully."
        }), 200

    except sqlite3.IntegrityError:

        return jsonify({
            "success": False,
            "message": (
                "Cannot delete a course with existing enrollments."
            )
        }), 409


# ========================================
# ENROLLMENT API
# ========================================

@app.route("/api/enrollments", methods=["POST"])
def api_enroll_student():

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({
            "success": False,
            "message": "Invalid JSON request."
        }), 400

    student_id = data.get("student_id")
    course_id = data.get("course_id")

    if student_id is None or course_id is None:
        return jsonify({
            "success": False,
            "message": "Student and course are required."
        }), 400

    try:
        enroll_student(
            int(student_id),
            int(course_id)
        )

        return jsonify({
            "success": True,
            "message": "Student enrolled successfully."
        }), 201

    except (ValueError, TypeError):

        return jsonify({
            "success": False,
            "message": "Invalid student or course ID."
        }), 400

    except sqlite3.IntegrityError:

        return jsonify({
            "success": False,
            "message": (
                "Invalid student/course or duplicate enrollment."
            )
        }), 409


@app.route("/api/courses/<int:course_id>/students")
def api_course_students(course_id):

    return jsonify({
        "success": True,
        "students": get_course_students(course_id)
    }), 200


@app.route("/api/students/<int:student_id>/courses")
def api_student_courses(student_id):

    return jsonify({
        "success": True,
        "courses": get_student_courses(student_id)
    }), 200


# ========================================
# FILE EXPLORER API
# ========================================

@app.route("/api/filesystem/summary", methods=["GET"])
def api_filesystem_summary():

    return jsonify({
        "success": True,
        "summary": get_filesystem_summary()
    }), 200


@app.route("/api/filesystem/roots", methods=["GET"])
def api_filesystem_roots():

    return jsonify({
        "success": True,
        "directories": get_student_root_directories()
    }), 200


@app.route(
    "/api/filesystem/directories/<int:directory_id>",
    methods=["GET"]
)
def api_directory_contents(directory_id):

    result = get_directory_contents(directory_id)

    if result is None:
        return jsonify({
            "success": False,
            "message": "Directory not found."
        }), 404

    return jsonify({
        "success": True,
        **result
    }), 200


# ========================================
# VIRTUAL DISK STATE API
# ========================================

@app.route("/api/filesystem/disk", methods=["GET"])
def api_get_disk_state():

    conn = get_db_connection()

    try:

        disk_rows = conn.execute("""
            SELECT
                d.block_number,
                d.block_type,
                d.file_id,
                f.allocation_type
            FROM disk_blocks d
            LEFT JOIN files f
                ON d.file_id = f.file_id
            ORDER BY d.block_number
        """).fetchall()

        disk_blocks = []

        for row in disk_rows:

            disk_blocks.append({
                "block_number": row["block_number"],
                "block_type": row["block_type"],
                "file_id": row["file_id"],
                "allocation_type": row["allocation_type"]
            })

        total_blocks = len(disk_blocks)

        free_count = sum(
            1 for block in disk_blocks
            if block["block_type"] == "free"
            and block["file_id"] is None
        )

        used_count = total_blocks - free_count

        return jsonify({
            "success": True,
            "total_blocks": total_blocks,
            "free_count": free_count,
            "used_count": used_count,
            "disk_blocks": disk_blocks
        }), 200

    finally:
        conn.close()


# ========================================
# FILE ALLOCATION SIMULATION PREVIEW API
# ========================================

@app.route(
    "/api/filesystem/simulation/preview",
    methods=["POST"]
)
def api_allocation_preview():

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({
            "success": False,
            "message": "Invalid JSON request."
        }), 400

    file_size = data.get("file_size_blocks")
    allocation_type = data.get("allocation_type")

    if (
        not isinstance(file_size, int)
        or isinstance(file_size, bool)
        or file_size <= 0
    ):
        return jsonify({
            "success": False,
            "message": "File size must be a positive integer."
        }), 400

    if allocation_type not in (
        "contiguous",
        "linked",
        "indexed"
    ):
        return jsonify({
            "success": False,
            "message": "Invalid allocation method."
        }), 400

    conn = get_db_connection()

    try:

        disk_rows = conn.execute("""
            SELECT
                d.block_number,
                d.block_type,
                d.file_id,
                f.allocation_type
            FROM disk_blocks d
            LEFT JOIN files f
                ON d.file_id = f.file_id
            ORDER BY d.block_number
        """).fetchall()

        disk_blocks = [
            {
                "block_number": row["block_number"],
                "block_type": row["block_type"],
                "file_id": row["file_id"],
                "allocation_type": row["allocation_type"]
            }
            for row in disk_rows
        ]

        free_blocks = [
            block["block_number"]
            for block in disk_blocks
            if (
                block["block_type"] == "free"
                and block["file_id"] is None
            )
        ]

        result = allocate_blocks(
            free_blocks,
            file_size,
            allocation_type
        )

        total_blocks = len(disk_blocks)
        free_count = len(free_blocks)
        used_count = total_blocks - free_count

        return jsonify({
            "success": True,
            "message": "Simulation preview generated.",
            "total_blocks": total_blocks,
            "free_count": free_count,
            "used_count": used_count,
            "disk_blocks": disk_blocks,
            "allocation": result
        }), 200

    except ValueError as error:

        return jsonify({
            "success": False,
            "message": str(error)
        }), 400

    finally:
        conn.close()


# ========================================
# VIRTUAL FILE CREATE API
# ========================================

@app.route(
    "/api/filesystem/files",
    methods=["POST"]
)
def api_create_file():

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({
            "success": False,
            "message": "Invalid JSON request."
        }), 400

    directory_id = data.get("directory_id")
    file_name = data.get("file_name")
    file_size_blocks = data.get("file_size_blocks")
    allocation_type = data.get("allocation_type")

    if (
        directory_id is None
        or file_name is None
        or file_size_blocks is None
        or allocation_type is None
    ):
        return jsonify({
            "success": False,
            "message": "All file information is required."
        }), 400

    try:

        directory_id = int(directory_id)

        result = create_file(
            directory_id=directory_id,
            file_name=file_name,
            file_size_blocks=file_size_blocks,
            allocation_type=allocation_type
        )

        return jsonify({
            "success": True,
            "message": "File created successfully.",
            "file": result
        }), 201

    except (ValueError, TypeError) as error:

        return jsonify({
            "success": False,
            "message": str(error)
        }), 400

    except sqlite3.IntegrityError:

        return jsonify({
            "success": False,
            "message": "Database constraint error."
        }), 409


# ========================================
# VIRTUAL FILE DETAILS API
# ========================================

@app.route(
    "/api/filesystem/files/<int:file_id>",
    methods=["GET"]
)
def api_get_file(file_id):

    result = get_file_details(file_id)

    if result is None:
        return jsonify({
            "success": False,
            "message": "File not found."
        }), 404

    return jsonify({
        "success": True,
        **result
    }), 200


# ========================================
# VIRTUAL FILE DELETE API
# ========================================

@app.route(
    "/api/filesystem/files/<int:file_id>",
    methods=["DELETE"]
)
def api_delete_file(file_id):

    try:

        result = delete_file(file_id)

        return jsonify({
            "success": True,
            "message": "File deleted successfully.",
            "deleted_file": result
        }), 200

    except ValueError as error:

        message = str(error)

        status_code = (
            404
            if message == "File not found."
            else 409
        )

        return jsonify({
            "success": False,
            "message": message
        }), status_code

    except sqlite3.IntegrityError:

        return jsonify({
            "success": False,
            "message": (
                "Cannot delete this file because related records exist."
            )
        }), 409


# ========================================
# BLOCK TO CYLINDER MAPPING API
# ========================================

@app.route("/api/disk/mapping", methods=["POST"])
def api_block_mapping():

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({
            "success": False,
            "message": "Invalid JSON request."
        }), 400

    block_numbers = data.get("blocks")

    blocks_per_cylinder = data.get(
        "blocks_per_cylinder", 10
    )

    if not isinstance(block_numbers, list):
        return jsonify({
            "success": False,
            "message": "Blocks must be provided as a list."
        }), 400

    if (
        not isinstance(blocks_per_cylinder, int)
        or isinstance(blocks_per_cylinder, bool)
        or blocks_per_cylinder <= 0
    ):
        return jsonify({
            "success": False,
            "message": (
                "Blocks per cylinder must be a positive integer."
            )
        }), 400

    conn = get_db_connection()

    try:

        disk_info = conn.execute("""
            SELECT
                COUNT(*) AS total_blocks,
                MAX(block_number) AS max_block
            FROM disk_blocks
        """).fetchone()

        if (
            disk_info["total_blocks"] == 0
            or disk_info["max_block"] is None
        ):
            return jsonify({
                "success": False,
                "message": "Virtual disk is empty."
            }), 400

        disk_size = disk_info["max_block"] + 1

        result = map_blocks_to_cylinders(
            block_numbers=block_numbers,
            blocks_per_cylinder=blocks_per_cylinder,
            disk_size=disk_size
        )

        return jsonify({
            "success": True,
            "message": "Block-to-cylinder mapping completed.",
            "blocks_per_cylinder": blocks_per_cylinder,
            "disk_size": disk_size,
            **result
        }), 200

    except ValueError as error:

        return jsonify({
            "success": False,
            "message": str(error)
        }), 400

    finally:
        conn.close()


# ========================================
# DISK SCHEDULING API
# ========================================

@app.route("/api/scheduling/run", methods=["POST"])
def api_run_scheduling():

    data = request.get_json(silent=True) or {}

    try:
        algorithm = str(
            data.get("algorithm", "")
        ).lower()

        requests_list = data.get("requests", [])
        head = data.get("head")
        disk_size = data.get("disk_size")
        direction = str(
            data.get("direction", "right")
        ).lower()

        if not isinstance(requests_list, list):
            raise ValueError("Requests must be a list.")

        if not all(
            isinstance(r, int) and not isinstance(r, bool)
            for r in requests_list
        ):
            raise ValueError("All requests must be integers.")

        if (
            not isinstance(head, int)
            or isinstance(head, bool)
        ):
            raise ValueError("Head position must be an integer.")

        if (
            not isinstance(disk_size, int)
            or isinstance(disk_size, bool)
        ):
            raise ValueError("Disk size must be an integer.")

        result = run_scheduling(
            algorithm=algorithm,
            requests=requests_list,
            head=head,
            disk_size=disk_size,
            direction=direction
        )
        result['timing'] = estimate_disk_time(
            result['sequence'],
            data.get('seek_ms_per_cylinder', 0.8),
            data.get('rotational_latency_ms', 4.2),
            data.get('transfer_ms', 0.5),
            data.get('rpm', 7200)
        )
        conn = get_db_connection()
        try:
            cur = conn.execute("INSERT INTO simulations(algorithm,initial_head,request_queue) VALUES(?,?,?)", (algorithm.upper(), head, json.dumps(requests_list)))
            conn.execute("INSERT INTO simulation_results(simulation_id,service_order,total_head_movement,average_head_movement) VALUES(?,?,?,?)", (cur.lastrowid, json.dumps(result['sequence']), result['total_head_movement'], result['average_head_movement']))
            conn.commit()
        finally:
            conn.close()

        return jsonify({
            "success": True,
            "result": result
        }), 200

    except ValueError as error:

        return jsonify({
            "success": False,
            "message": str(error)
        }), 400

    except Exception:

        return jsonify({
            "success": False,
            "message": "An internal server error occurred."
        }), 500



# ========================================
# EXTENDED PROPOSAL MODULES
# ========================================
from modules.fragmentation import analyze_fragmentation
from modules.defragmentation import compact_disk
from modules.buffer_cache import LRUCache
from modules.disk_timing import estimate_disk_time
import json, csv, io


def _ensure_extended_schema():
    conn = get_db_connection()
    try:
        conn.executescript("""
        CREATE TABLE IF NOT EXISTS cache_runs(
            run_id INTEGER PRIMARY KEY AUTOINCREMENT,
            capacity INTEGER NOT NULL,
            request_queue TEXT NOT NULL,
            result_json TEXT NOT NULL,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS defragmentation_logs(
            log_id INTEGER PRIMARY KEY AUTOINCREMENT,
            moved_blocks INTEGER NOT NULL,
            mapping_json TEXT NOT NULL,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        DROP TABLE IF EXISTS workload_runs;
        """)
        conn.commit()
    finally:
        conn.close()


init_db()
_ensure_extended_schema()


def _disk_rows(conn):
    return [dict(row) for row in conn.execute("""
        SELECT d.block_number, d.block_type, d.file_id, d.next_block,
               f.file_name, f.allocation_type
        FROM disk_blocks AS d
        LEFT JOIN files AS f ON f.file_id = d.file_id
        ORDER BY d.block_number
    """).fetchall()]


def _dashboard_snapshot():
    """Build live dashboard metrics from the current SQLite database."""
    conn = get_db_connection()
    try:
        def count(sql):
            return int(conn.execute(sql).fetchone()[0] or 0)

        students = count("SELECT COUNT(*) FROM students")
        courses = count("SELECT COUNT(*) FROM courses")
        folders = count("SELECT COUNT(*) FROM directories")
        files = count("SELECT COUNT(*) FROM files")
        used_blocks = count("SELECT COUNT(*) FROM disk_blocks WHERE block_type <> 'free'")
        free_blocks = count("SELECT COUNT(*) FROM disk_blocks WHERE block_type = 'free'")
        total_row = conn.execute(
            "SELECT total_blocks FROM disk_config WHERE config_id = 1"
        ).fetchone()
        total_blocks = int(total_row[0]) if total_row else used_blocks + free_blocks
        pending_io = count("SELECT COUNT(*) FROM io_requests WHERE status = 'pending'")
        scheduling_runs = count("SELECT COUNT(*) FROM simulations")
        cache_runs = count("SELECT COUNT(*) FROM cache_runs")
        defragmentations = count("SELECT COUNT(*) FROM defragmentation_logs")

        disk_analysis = analyze_fragmentation(_disk_rows(conn))
        utilization = round((used_blocks / total_blocks) * 100, 1) if total_blocks else 0

        recent_rows = conn.execute("""
            SELECT s.simulation_id, s.algorithm, s.created_at,
                   r.total_head_movement
            FROM simulations AS s
            LEFT JOIN simulation_results AS r ON r.simulation_id = s.simulation_id
            ORDER BY s.simulation_id DESC
            LIMIT 5
        """).fetchall()

        allocation_rows = conn.execute("""
            SELECT allocation_type, COUNT(*) AS total
            FROM files
            GROUP BY allocation_type
            ORDER BY allocation_type
        """).fetchall()

        return {
            "students": students,
            "courses": courses,
            "folders": folders,
            "files": files,
            "used_blocks": used_blocks,
            "free_blocks": free_blocks,
            "total_blocks": total_blocks,
            "utilization_percent": utilization,
            "pending_io": pending_io,
            "scheduling_runs": scheduling_runs,
            "cache_runs": cache_runs,
            "defragmentations": defragmentations,
            "fragmentation_percent": disk_analysis.get("external_fragmentation_percent", 0),
            "largest_free_region": disk_analysis.get("largest_contiguous_free_region", 0),
            "recent_simulations": [dict(row) for row in recent_rows],
            "allocation_distribution": [dict(row) for row in allocation_rows],
        }
    finally:
        conn.close()


@app.route('/api/dashboard/summary')
def api_dashboard_summary():
    return jsonify({"success": True, "stats": _dashboard_snapshot()}), 200


@app.route('/api/filesystem/fragmentation')
def api_fragmentation():
    requested = request.args.get('request_blocks', type=int)
    conn = get_db_connection()
    try:
        rows = _disk_rows(conn)
        analysis = analyze_fragmentation(rows, requested_blocks=requested)
        analysis['disk_blocks'] = rows
        return jsonify({'success': True, 'analysis': analysis})
    except ValueError as error:
        return jsonify({'success': False, 'message': str(error)}), 400
    finally:
        conn.close()


@app.route('/api/filesystem/defragment', methods=['POST'])
def api_defragment():
    conn = get_db_connection()
    try:
        conn.execute('BEGIN IMMEDIATE')
        disk_before = _disk_rows(conn)
        before = analyze_fragmentation(disk_before)
        result = compact_disk(conn)
        disk_after = _disk_rows(conn)
        after = analyze_fragmentation(disk_after)
        conn.execute(
            'INSERT INTO defragmentation_logs(moved_blocks,mapping_json) VALUES(?,?)',
            (result['moved_blocks'], json.dumps(result['mapping']))
        )
        conn.commit()
        return jsonify({
            'success': True,
            'before': before,
            'after': after,
            'result': result,
            'disk_before': disk_before,
            'disk_after': disk_after,
            'message': (
                'Defragmentation completed. Free blocks are now consolidated.'
                if result['moved_blocks'] else
                'The disk was already compact; no allocated blocks needed to move.'
            )
        })
    except Exception as error:
        conn.rollback()
        return jsonify({'success': False, 'message': str(error)}), 400
    finally:
        conn.close()


@app.route('/api/cache/run', methods=['POST'])
def api_cache_run():
    data = request.get_json(silent=True) or {}
    requests_list = data.get('requests')
    capacity = data.get('capacity', 4)

    if not isinstance(requests_list, list):
        return jsonify({'success': False, 'message': 'Requests must be a list of non-negative block numbers.'}), 400
    if len(requests_list) < 1:
        return jsonify({'success': False, 'message': 'Enter at least one disk block request.'}), 400
    if len(requests_list) > 200:
        return jsonify({'success': False, 'message': 'A simulation can contain at most 200 block requests.'}), 400
    if any(not isinstance(x, int) or isinstance(x, bool) or x < 0 for x in requests_list):
        return jsonify({'success': False, 'message': 'Requests must contain only non-negative integer block numbers.'}), 400

    try:
        cache = LRUCache(capacity)
        events = cache.run(requests_list)
        result = {
            'events': events,
            'summary': cache.summary(),
            'capacity': capacity,
        }
        conn = get_db_connection()
        try:
            cur = conn.execute(
                'INSERT INTO cache_runs(capacity,request_queue,result_json) VALUES(?,?,?)',
                (capacity, json.dumps(requests_list), json.dumps(result))
            )
            result['run_id'] = cur.lastrowid
            conn.execute(
                'UPDATE cache_runs SET result_json=? WHERE run_id=?',
                (json.dumps(result), cur.lastrowid)
            )
            conn.commit()
        finally:
            conn.close()
        return jsonify({'success': True, 'result': result}), 200
    except ValueError as error:
        return jsonify({'success': False, 'message': str(error)}), 400
    except Exception:
        app.logger.exception('LRU cache simulation failed')
        return jsonify({'success': False, 'message': 'The cache simulation could not be saved. Please try again.'}), 500


@app.route('/api/cache/history', methods=['GET'])
def api_cache_history():
    conn = get_db_connection()
    try:
        rows = conn.execute(
            'SELECT run_id, capacity, request_queue, result_json, created_at '
            'FROM cache_runs ORDER BY run_id DESC LIMIT 8'
        ).fetchall()
        history = []
        for row in rows:
            try:
                result = json.loads(row['result_json'] or '{}')
            except (TypeError, json.JSONDecodeError):
                result = {}
            history.append({
                'run_id': row['run_id'],
                'capacity': row['capacity'],
                'request_queue': json.loads(row['request_queue'] or '[]'),
                'summary': result.get('summary', {}),
                'created_at': row['created_at'],
            })
        return jsonify({'success': True, 'history': history}), 200
    finally:
        conn.close()

@app.route('/api/disk/timing', methods=['POST'])
def api_disk_timing():
    data=request.get_json(silent=True) or {}; sequence=data.get('sequence')
    if not isinstance(sequence,list) or any(not isinstance(x,int) or isinstance(x,bool) or x<0 for x in sequence): return jsonify({'success':False,'message':'Sequence must contain non-negative integer cylinder numbers.'}),400
    try:
        result=estimate_disk_time(sequence,data.get('seek_ms_per_cylinder',0.8),data.get('rotational_latency_ms',4.2),data.get('transfer_ms',0.5),data.get('rpm',7200))
        return jsonify({'success':True,'result':result})
    except ValueError as e: return jsonify({'success':False,'message':str(e)}),400

@app.route('/api/analytics/summary')
def api_analytics_summary():
    conn = get_db_connection()
    try:
        disk = analyze_fragmentation(_disk_rows(conn))
        sched = conn.execute('SELECT COUNT(*) n FROM simulations').fetchone()['n']
        cache = conn.execute('SELECT COUNT(*) n FROM cache_runs').fetchone()['n']
        defrags = conn.execute('SELECT COUNT(*) n FROM defragmentation_logs').fetchone()['n']
        alloc = conn.execute('SELECT allocation_type,COUNT(*) total FROM files GROUP BY allocation_type').fetchall()
        recent = conn.execute(
            'SELECT simulation_id,algorithm,initial_head,request_queue,created_at '
            'FROM simulations ORDER BY simulation_id DESC LIMIT 20'
        ).fetchall()
        return jsonify({
            'success': True,
            'storage': disk,
            'counts': {
                'scheduling_simulations': sched,
                'cache_runs': cache,
                'defragmentations': defrags,
            },
            'allocation_distribution': [dict(row) for row in alloc],
            'recent_simulations': [dict(row) for row in recent],
        })
    finally:
        conn.close()


@app.route('/api/simulations/history')
def api_simulation_history():
    conn=get_db_connection()
    try:
        rows=conn.execute('SELECT s.simulation_id,s.algorithm,s.initial_head,s.request_queue,s.created_at,r.service_order,r.total_head_movement,r.average_head_movement FROM simulations s LEFT JOIN simulation_results r ON r.simulation_id=s.simulation_id ORDER BY s.simulation_id DESC LIMIT 100').fetchall()
        return jsonify({'success':True,'history':[dict(r) for r in rows]})
    finally: conn.close()

@app.route('/api/scheduling/compare', methods=['POST'])
def api_scheduling_compare():
    data=request.get_json(silent=True) or {}
    try:
        reqs=data.get('requests',[]); head=data.get('head'); size=data.get('disk_size'); direction=data.get('direction','right')
        results=[]
        for alg in ['fcfs','sstf','scan','c_scan','look']:
            r=run_scheduling(alg,reqs,head,size,direction); results.append(r)
        return jsonify({'success':True,'results':results})
    except (ValueError,TypeError) as e: return jsonify({'success':False,'message':str(e)}),400

@app.route('/api/filesystem/files/<int:file_id>', methods=['PATCH'])
def api_update_file(file_id):
    data=request.get_json(silent=True) or {}; name=str(data.get('file_name') or '').strip(); directory=data.get('directory_id')
    if not name: return jsonify({'success':False,'message':'File name is required.'}),400
    conn=get_db_connection()
    try:
        row=conn.execute('SELECT directory_id FROM files WHERE file_id=?',(file_id,)).fetchone()
        if not row: return jsonify({'success':False,'message':'File not found.'}),404
        dest=int(directory) if directory is not None else row['directory_id']
        if not conn.execute('SELECT 1 FROM directories WHERE directory_id=?',(dest,)).fetchone(): return jsonify({'success':False,'message':'Destination directory not found.'}),404
        duplicate=conn.execute('SELECT 1 FROM files WHERE directory_id=? AND file_name=? COLLATE NOCASE AND file_id<>?',(dest,name,file_id)).fetchone()
        if duplicate: return jsonify({'success':False,'message':'A file with this name already exists in the destination.'}),409
        conn.execute('UPDATE files SET file_name=?,directory_id=?,updated_at=CURRENT_TIMESTAMP WHERE file_id=?',(name,dest,file_id)); conn.commit()
        return jsonify({'success':True,'message':'File updated successfully.'})
    except (ValueError,TypeError): return jsonify({'success':False,'message':'Invalid directory ID.'}),400
    finally: conn.close()

@app.route('/api/reports/analytics.csv')
def api_export_analytics():
    conn=get_db_connection()
    try:
        rows=conn.execute('SELECT simulation_id,algorithm,initial_head,request_queue,created_at FROM simulations ORDER BY simulation_id DESC').fetchall()
        output=io.StringIO(); writer=csv.writer(output); writer.writerow(['Simulation ID','Algorithm','Initial Head','Request Queue','Created At'])
        for r in rows: writer.writerow([r['simulation_id'],r['algorithm'],r['initial_head'],r['request_queue'],r['created_at']])
        from flask import Response
        return Response(output.getvalue(),mimetype='text/csv',headers={'Content-Disposition':'attachment; filename=campusos_simulation_history.csv'})
    finally: conn.close()


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
