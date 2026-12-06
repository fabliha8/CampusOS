
from database import get_db_connection
from modules.directories import ensure_student_root_directory


def get_all_students():
    conn = get_db_connection()
    try:
        students = conn.execute("""
            SELECT student_id, student_code, full_name,
                   email, created_at
            FROM students
            ORDER BY student_id DESC
        """).fetchall()

        return [dict(student) for student in students]
    finally:
        conn.close()


def get_student(student_id):
    conn = get_db_connection()
    try:
        student = conn.execute("""
            SELECT student_id, student_code, full_name,
                   email, created_at
            FROM students
            WHERE student_id = ?
        """, (student_id,)).fetchone()

        return dict(student) if student else None
    finally:
        conn.close()


def create_student(student_code, full_name, email=None):
    conn = get_db_connection()
    try:
        cursor = conn.execute("""
            INSERT INTO students (
                student_code,
                full_name,
                email
            )
            VALUES (?, ?, ?)
        """, (student_code, full_name, email))

        student_id = cursor.lastrowid

        # Automatically create the student's root directory.
        ensure_student_root_directory(conn, student_id)

        conn.commit()

        student = conn.execute("""
            SELECT student_id, student_code, full_name,
                   email, created_at
            FROM students
            WHERE student_id = ?
        """, (student_id,)).fetchone()

        return dict(student)

    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def update_student(student_id, student_code, full_name, email=None):
    conn = get_db_connection()
    try:
        cursor = conn.execute("""
            UPDATE students
            SET student_code = ?,
                full_name = ?,
                email = ?
            WHERE student_id = ?
        """, (
            student_code,
            full_name,
            email,
            student_id
        ))

        if cursor.rowcount == 0:
            conn.rollback()
            return None

        # Update the root folder name after editing student details.
        ensure_student_root_directory(conn, student_id)

        conn.commit()

        student = conn.execute("""
            SELECT student_id, student_code, full_name,
                   email, created_at
            FROM students
            WHERE student_id = ?
        """, (student_id,)).fetchone()

        return dict(student)

    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def delete_student(student_id):
    conn = get_db_connection()
    try:
        cursor = conn.execute("""
            DELETE FROM students
            WHERE student_id = ?
        """, (student_id,))

        conn.commit()
        return cursor.rowcount > 0

    finally:
        conn.close()
