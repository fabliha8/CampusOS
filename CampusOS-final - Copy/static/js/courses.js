
document.addEventListener("DOMContentLoaded", () => {
    const form = document.getElementById("course-form");
    const courseList = document.getElementById("course-list");
    const message = document.getElementById("course-message");

    const idInput = document.getElementById("course-id");
    const codeInput = document.getElementById("course-code");
    const nameInput = document.getElementById("course-name");

    const saveButton = document.getElementById("course-save");
    const cancelButton = document.getElementById("course-cancel");
    const refreshButton = document.getElementById("course-refresh");

    const studentSelect = document.getElementById("enroll-student");
    const courseSelect = document.getElementById("enroll-course");
    const viewCourse = document.getElementById("view-course");

    const enrollmentForm = document.getElementById("enrollment-form");
    const enrollmentMessage = document.getElementById("enrollment-message");
    const courseStudents = document.getElementById("course-students");
    const courseTotalCount = document.getElementById("course-total-count");

    // Display messages
    function showMessage(element, text, error = false) {
        element.textContent = text;
        element.className = `module-message ${error ? "is-error" : "is-success"}`;
    }

    // Create table cell
    function cell(value) {
        const td = document.createElement("td");
        td.textContent = value ?? "—";
        return td;
    }

    // API helper
    async function api(url, options = {}) {
        const response = await fetch(url, options);

        const contentType = response.headers.get("content-type") || "";

        if (!contentType.includes("application/json")) {
            throw new Error(
                "Server did not return JSON. Check Flask terminal."
            );
        }

        const data = await response.json();

        if (!response.ok || !data.success) {
            throw new Error(data.message || "Request failed.");
        }

        return data;
    }

    // Load courses
    async function loadCourses() {
        courseList.replaceChildren();

        const row = document.createElement("tr");
        const loading = cell("Loading courses...");
        loading.colSpan = 4;

        row.appendChild(loading);
        courseList.appendChild(row);

        try {
            const data = await api("/api/courses");

            if (courseTotalCount) {
                courseTotalCount.textContent = (data.courses || []).length;
            }
            courseList.replaceChildren();
            courseSelect.replaceChildren();
            viewCourse.replaceChildren();

            courseSelect.add(new Option("Select Course", ""));
            viewCourse.add(new Option("Select Course", ""));

            if (!data.courses || data.courses.length === 0) {
                const empty = document.createElement("tr");
                const td = cell("No courses found.");
                td.colSpan = 4;

                empty.appendChild(td);
                courseList.appendChild(empty);
            }

            data.courses.forEach(course => {
                const tr = document.createElement("tr");

                tr.appendChild(cell(course.course_id));
                tr.appendChild(cell(course.course_code));
                tr.appendChild(cell(course.course_name));

                const actions = document.createElement("td");

                // Edit button
                const edit = document.createElement("button");
                edit.textContent = "Edit";
                edit.className = "btn";
                edit.type = "button";

                edit.addEventListener("click", () => {
                    editCourse(course);
                });

                // Delete button
                const del = document.createElement("button");
                del.textContent = "Delete";
                del.className = "btn btn-secondary";
                del.type = "button";

                del.addEventListener("click", () => {
                    deleteCourse(course.course_id);
                });

                actions.append(edit, del);
                tr.appendChild(actions);
                courseList.appendChild(tr);

                const option = new Option(
                    `${course.course_code} - ${course.course_name}`,
                    course.course_id
                );

                courseSelect.add(option.cloneNode(true));
                viewCourse.add(option);
            });

        } catch (error) {
            courseList.replaceChildren();

            const tr = document.createElement("tr");
            const td = cell(error.message);
            td.colSpan = 4;

            tr.appendChild(td);
            courseList.appendChild(tr);
        }
    }

    // Load students for enrollment dropdown
    async function loadStudents() {
        try {
            const data = await api("/api/students");

            studentSelect.replaceChildren();
            studentSelect.add(new Option("Select Student", ""));

            data.students.forEach(student => {
                studentSelect.add(
                    new Option(
                        `${student.student_code} - ${student.full_name}`,
                        student.student_id
                    )
                );
            });

        } catch (error) {
            showMessage(enrollmentMessage, error.message, true);
        }
    }

    // Reset course form
    function resetForm() {
        form.reset();
        idInput.value = "";

        document.getElementById("course-form-title").textContent =
            "Add New Course";

        saveButton.textContent = "Add Course";
        cancelButton.hidden = true;
    }

    // Edit course
    function editCourse(course) {
        idInput.value = course.course_id;
        codeInput.value = course.course_code;
        nameInput.value = course.course_name;

        document.getElementById("course-form-title").textContent =
            "Update Course";

        saveButton.textContent = "Update Course";
        cancelButton.hidden = false;

        form.scrollIntoView({
            behavior: "smooth"
        });
    }

    // Add or update course
    form.addEventListener("submit", async event => {
        event.preventDefault();

        const id = idInput.value;
        const editing = Boolean(id);

        const payload = {
            course_code: codeInput.value.trim(),
            course_name: nameInput.value.trim()
        };

        saveButton.disabled = true;

        try {
            const data = await api(
                editing ? `/api/courses/${id}` : "/api/courses",
                {
                    method: editing ? "PUT" : "POST",
                    headers: {
                        "Content-Type": "application/json"
                    },
                    body: JSON.stringify(payload)
                }
            );

            showMessage(message, data.message);
            resetForm();
            await loadCourses();

        } catch (error) {
            showMessage(message, error.message, true);

        } finally {
            saveButton.disabled = false;
        }
    });

    // Delete course
    async function deleteCourse(id) {
        if (!confirm("Delete this course?")) {
            return;
        }

        try {
            const data = await api(`/api/courses/${id}`, {
                method: "DELETE"
            });

            showMessage(message, data.message);
            await loadCourses();

        } catch (error) {
            showMessage(message, error.message, true);
        }
    }

    // Enroll student
    enrollmentForm.addEventListener("submit", async event => {
        event.preventDefault();

        if (!studentSelect.value || !courseSelect.value) {
            showMessage(
                enrollmentMessage,
                "Please select both student and course.",
                true
            );
            return;
        }

        try {
            const data = await api("/api/enrollments", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify({
                    student_id: studentSelect.value,
                    course_id: courseSelect.value
                })
            });

            showMessage(enrollmentMessage, data.message);
            enrollmentForm.reset();

            if (viewCourse.value) {
                await loadCourseStudents(viewCourse.value);
            }

        } catch (error) {
            showMessage(enrollmentMessage, error.message, true);
        }
    });

    // Load students enrolled in selected course
    async function loadCourseStudents(courseId) {
        courseStudents.replaceChildren();

        if (!courseId) {
            const tr = document.createElement("tr");
            const td = cell("Select a course.");
            td.colSpan = 3;

            tr.appendChild(td);
            courseStudents.appendChild(tr);
            return;
        }

        try {
            const data = await api(
                `/api/courses/${courseId}/students`
            );

            courseStudents.replaceChildren();

            if (!data.students || data.students.length === 0) {
                const tr = document.createElement("tr");
                const td = cell("No enrolled students.");
                td.colSpan = 3;

                tr.appendChild(td);
                courseStudents.appendChild(tr);
                return;
            }

            data.students.forEach(student => {
                const tr = document.createElement("tr");

                // Show unique Student ID, e.g. C231413
                tr.appendChild(cell(student.student_code));

                tr.appendChild(cell(student.full_name));
                tr.appendChild(cell(student.email));

                courseStudents.appendChild(tr);
            });

        } catch (error) {
            const tr = document.createElement("tr");
            const td = cell(error.message);
            td.colSpan = 3;

            tr.appendChild(td);
            courseStudents.appendChild(tr);
        }
    }

    // Course selection
    viewCourse.addEventListener("change", () => {
        loadCourseStudents(viewCourse.value);
    });

    // Cancel course editing
    cancelButton.addEventListener("click", resetForm);

    // Refresh courses
    refreshButton.addEventListener("click", loadCourses);

    // Initial loading
    loadCourses();
    loadStudents();
});
