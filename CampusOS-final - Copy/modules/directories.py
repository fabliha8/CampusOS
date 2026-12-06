
import re


def make_folder_name(value):
    """Convert a label into a safe virtual directory name."""
    value = str(value or "").strip()
    value = re.sub(r"[^\w.-]+", "_", value)
    return value.strip("._") or "Unnamed"


def student_root_name(student_code, full_name):
    return (
        f"{make_folder_name(student_code)}_"
        f"{make_folder_name(full_name)}"
    )


def ensure_student_root_directory(conn, student_id):
    """Create or return a student's root directory."""
    student = conn.execute("""
        SELECT student_code, full_name
        FROM students
        WHERE student_id = ?
    """, (student_id,)).fetchone()

    if student is None:
        raise ValueError("Student not found.")

    folder_name = student_root_name(
        student["student_code"],
        student["full_name"]
    )

    root = conn.execute("""
        SELECT directory_id
        FROM directories
        WHERE student_id = ?
          AND course_id IS NULL
          AND parent_directory_id IS NULL
        LIMIT 1
    """, (student_id,)).fetchone()

    if root:
        conn.execute("""
            UPDATE directories
            SET directory_name = ?
            WHERE directory_id = ?
        """, (folder_name, root["directory_id"]))

        return root["directory_id"]

    cursor = conn.execute("""
        INSERT INTO directories (
            student_id,
            course_id,
            parent_directory_id,
            directory_name
        )
        VALUES (?, NULL, NULL, ?)
    """, (student_id, folder_name))

    return cursor.lastrowid


def ensure_course_directory(conn, student_id, course_id):
    """Create a course folder inside the student's root directory."""
    course = conn.execute("""
        SELECT course_code
        FROM courses
        WHERE course_id = ?
    """, (course_id,)).fetchone()

    if course is None:
        raise ValueError("Course not found.")

    root_id = ensure_student_root_directory(conn, student_id)
    folder_name = make_folder_name(course["course_code"])

    existing = conn.execute("""
        SELECT directory_id
        FROM directories
        WHERE student_id = ?
          AND course_id = ?
          AND parent_directory_id = ?
        LIMIT 1
    """, (student_id, course_id, root_id)).fetchone()

    if existing:
        conn.execute("""
            UPDATE directories
            SET directory_name = ?
            WHERE directory_id = ?
        """, (folder_name, existing["directory_id"]))

        return existing["directory_id"]

    cursor = conn.execute("""
        INSERT INTO directories (
            student_id,
            course_id,
            parent_directory_id,
            directory_name
        )
        VALUES (?, ?, ?, ?)
    """, (
        student_id,
        course_id,
        root_id,
        folder_name
    ))

    return cursor.lastrowid


def backfill_existing_directories():
    """Create missing folders for students and existing enrollments."""
    from database import get_db_connection

    conn = get_db_connection()

    try:
        students = conn.execute("""
            SELECT student_id
            FROM students
        """).fetchall()

        for student in students:
            ensure_student_root_directory(
                conn,
                student["student_id"]
            )

        enrollments = conn.execute("""
            SELECT student_id, course_id
            FROM enrollments
        """).fetchall()

        for enrollment in enrollments:
            ensure_course_directory(
                conn,
                enrollment["student_id"],
                enrollment["course_id"]
            )

        conn.commit()
        return True

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()
