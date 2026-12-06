
import sqlite3

from database import get_db_connection
from modules.directories import ensure_course_directory


def get_all_courses():
    conn = get_db_connection()
    try:
        rows = conn.execute("""
            SELECT course_id, course_code, course_name
            FROM courses
            ORDER BY course_id DESC
        """).fetchall()

        return [dict(row) for row in rows]
    finally:
        conn.close()


def get_course_by_id(course_id):
    conn = get_db_connection()
    try:
        row = conn.execute("""
            SELECT course_id, course_code, course_name
            FROM courses
            WHERE course_id = ?
        """, (course_id,)).fetchone()

        return dict(row) if row else None
    finally:
        conn.close()


def create_course(course_code, course_name):
    conn = get_db_connection()
    try:
        cursor = conn.execute("""
            INSERT INTO courses (course_code, course_name)
            VALUES (?, ?)
        """, (course_code, course_name))

        course_id = cursor.lastrowid
        conn.commit()

        return get_course_by_id(course_id)

    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def update_course(course_id, course_code, course_name):
    conn = get_db_connection()
    try:
        cursor = conn.execute("""
            UPDATE courses
            SET course_code = ?,
                course_name = ?
            WHERE course_id = ?
        """, (course_code, course_name, course_id))

        if cursor.rowcount == 0:
            conn.rollback()
            return None

        # Rename existing folders for this course.
        conn.execute("""
            UPDATE directories
            SET directory_name = ?
            WHERE course_id = ?
        """, (course_code, course_id))

        conn.commit()

        row = conn.execute("""
            SELECT course_id, course_code, course_name
            FROM courses
            WHERE course_id = ?
        """, (course_id,)).fetchone()

        return dict(row)

    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def delete_course(course_id):
    conn = get_db_connection()
    try:
        cursor = conn.execute("""
            DELETE FROM courses
            WHERE course_id = ?
        """, (course_id,))

        conn.commit()
        return cursor.rowcount > 0

    finally:
        conn.close()


def enroll_student(student_id, course_id):
    conn = get_db_connection()
    try:
        # Check that both records exist.
        student = conn.execute("""
            SELECT student_id
            FROM students
            WHERE student_id = ?
        """, (student_id,)).fetchone()

        course = conn.execute("""
            SELECT course_id
            FROM courses
            WHERE course_id = ?
        """, (course_id,)).fetchone()

        if student is None:
            raise ValueError("Student not found.")

        if course is None:
            raise ValueError("Course not found.")

        # Save the enrollment.
        conn.execute("""
            INSERT INTO enrollments (student_id, course_id)
            VALUES (?, ?)
        """, (student_id, course_id))

        # Automatically create the course folder.
        ensure_course_directory(conn, student_id, course_id)

        conn.commit()
        return True

    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def get_course_students(course_id):
    conn = get_db_connection()
    try:
        rows = conn.execute("""
            SELECT
                s.student_id,
                s.student_code,
                s.full_name,
                s.email
            FROM students AS s
            INNER JOIN enrollments AS e
                ON s.student_id = e.student_id
            WHERE e.course_id = ?
            ORDER BY s.full_name
        """, (course_id,)).fetchall()

        return [dict(row) for row in rows]
    finally:
        conn.close()


def get_student_courses(student_id):
    conn = get_db_connection()
    try:
        rows = conn.execute("""
            SELECT
                c.course_id,
                c.course_code,
                c.course_name
            FROM courses AS c
            INNER JOIN enrollments AS e
                ON c.course_id = e.course_id
            WHERE e.student_id = ?
            ORDER BY c.course_code
        """, (student_id,)).fetchall()

        return [dict(row) for row in rows]
    finally:
        conn.close()
