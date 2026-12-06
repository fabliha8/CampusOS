
document.addEventListener("DOMContentLoaded", () => {
    const studentForm = document.getElementById("student-form");
    const studentList = document.getElementById("student-list");
    const studentMessage = document.getElementById("student-message");

    const studentIdInput = document.getElementById("student-id");
    const studentCodeInput = document.getElementById("student-code");
    const fullNameInput = document.getElementById("full-name");
    const emailInput = document.getElementById("email");

    const formTitle = document.getElementById("form-title");
    const saveButton = document.getElementById("save-button");
    const cancelButton = document.getElementById("cancel-button");
    const refreshButton = document.getElementById("refresh-button");
    const studentTotalCount = document.getElementById("student-total-count");

    // Show success or error message
    function showMessage(message, type = "success") {
        studentMessage.textContent = message;
        studentMessage.className = `module-message ${type === "error" ? "is-error" : "is-success"}`;
    }

    // Create table cell
    function createCell(value) {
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

    // Load all students
    async function loadStudents() {
        studentList.replaceChildren();

        const loadingRow = document.createElement("tr");
        const loadingCell = createCell("Loading students...");
        loadingCell.colSpan = 4;

        loadingRow.appendChild(loadingCell);
        studentList.appendChild(loadingRow);

        try {
            const data = await api("/api/students");

            if (studentTotalCount) {
                studentTotalCount.textContent = (data.students || []).length;
            }
            studentList.replaceChildren();

            if (!data.students || data.students.length === 0) {
                const row = document.createElement("tr");
                const td = createCell(
                    "No students found. Add your first student."
                );

                td.colSpan = 4;
                row.appendChild(td);
                studentList.appendChild(row);
                return;
            }

            data.students.forEach(student => {
                const row = document.createElement("tr");

                // Show unique Student ID, e.g. C231413
                row.appendChild(createCell(student.student_code));

                row.appendChild(createCell(student.full_name));
                row.appendChild(createCell(student.email));

                const actionCell = document.createElement("td");

                // Edit button
                const editButton = document.createElement("button");
                editButton.type = "button";
                editButton.textContent = "Edit";
                editButton.className = "btn";

                editButton.addEventListener("click", () => {
                    editStudent(student);
                });

                // Delete button
                const deleteButton = document.createElement("button");
                deleteButton.type = "button";
                deleteButton.textContent = "Delete";
                deleteButton.className = "btn btn-secondary";

                deleteButton.addEventListener("click", () => {
                    deleteStudent(student.student_id);
                });

                actionCell.appendChild(editButton);
                actionCell.appendChild(deleteButton);

                row.appendChild(actionCell);
                studentList.appendChild(row);
            });

        } catch (error) {
            studentList.replaceChildren();

            const row = document.createElement("tr");
            const td = createCell("Error: " + error.message);

            td.colSpan = 4;
            row.appendChild(td);
            studentList.appendChild(row);
        }
    }

    // Add or update student
    studentForm.addEventListener("submit", async event => {
        event.preventDefault();

        const internalId = studentIdInput.value;
        const isEditing = Boolean(internalId);

        const studentData = {
            student_code: studentCodeInput.value.trim().toUpperCase(),
            full_name: fullNameInput.value.trim(),
            email: emailInput.value.trim()
        };

        const url = isEditing
            ? `/api/students/${internalId}`
            : "/api/students";

        const method = isEditing ? "PUT" : "POST";

        if (!studentData.student_code || !studentData.full_name) {
            showMessage("Student ID and name are required.", "error");
            return;
        }

        saveButton.disabled = true;
        saveButton.textContent = "Saving...";

        try {
            const data = await api(url, {
                method: method,
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify(studentData)
            });

            showMessage(data.message);

            resetForm();
            await loadStudents();

        } catch (error) {
            showMessage(error.message, "error");

        } finally {
            saveButton.disabled = false;
            saveButton.textContent = isEditing
                ? "Update Student"
                : "Add Student";
        }
    });

    // Edit student
    function editStudent(student) {
        studentIdInput.value = student.student_id;

        studentCodeInput.value = student.student_code || "";
        fullNameInput.value = student.full_name || "";
        emailInput.value = student.email || "";

        formTitle.textContent = "Update Student";
        saveButton.textContent = "Update Student";
        cancelButton.hidden = false;

        showMessage("Editing student: " + student.student_code);

        studentForm.scrollIntoView({
            behavior: "smooth",
            block: "center"
        });
    }

    // Reset form
    function resetForm() {
        studentForm.reset();
        studentIdInput.value = "";

        formTitle.textContent = "Add New Student";
        saveButton.textContent = "Add Student";
        cancelButton.hidden = true;
    }

    // Cancel editing
    cancelButton.addEventListener("click", () => {
        resetForm();
        showMessage("Edit cancelled.");
    });

    // Delete student
    async function deleteStudent(internalId) {
        if (!confirm("Are you sure you want to delete this student?")) {
            return;
        }

        try {
            const data = await api(`/api/students/${internalId}`, {
                method: "DELETE"
            });

            showMessage(data.message);
            await loadStudents();

        } catch (error) {
            showMessage(error.message, "error");
        }
    }

    // Refresh student list
    refreshButton.addEventListener("click", loadStudents);

    // Initial loading
    loadStudents();
});
