const API_URL = "http://127.0.0.1:8000";
const gradePoints = [0, 5, 6, 7, 8, 9, 10];
const gradeLabels = ['F', 'E', 'D', 'C', 'B', 'A', 'S'];

let coursesData = []; // Store local state to calculate GPA quickly

// Load courses from the backend when the page opens
window.onload = async () => {
    await fetchCourses();
};

async function fetchCourses() {
    const response = await fetch(`${API_URL}/courses`);
    coursesData = await response.json();
    renderCourses();
    calculateCGPA();
}

async function addCourse() {
    const name = document.getElementById("courseName").value;
    const credits = document.getElementById("courseCredits").value;
    const sem = document.getElementById("courseSem").value;

    if (!name) return alert("Please enter a course name.");

    // Send data to backend
    await fetch(`${API_URL}/courses`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ name: name, credits: parseInt(credits), semester: parseInt(sem) })
    });

    // Clear input and refresh
    document.getElementById("courseName").value = "";
    await fetchCourses();
}

async function deleteCourse(id) {
    await fetch(`${API_URL}/courses/${id}`, { method: "DELETE" });
    await fetchCourses();
}

async function updateGrade(id, newGradeIndex) {
    // Instantly update the local state so the UI feels fast
    const courseIndex = coursesData.findIndex(c => c.id === id);
    if(courseIndex !== -1) {
        coursesData[courseIndex].grade_index = parseInt(newGradeIndex);
        
        // Update visual label
        const label = document.getElementById(`grade-label-${id}`);
        const gradeText = gradeLabels[newGradeIndex];
        label.innerText = gradeText;
        label.style.color = gradeText === 'F' ? '#e74c3c' : '#e67e22';

        calculateCGPA();
    }

    // Send the update to the backend silently
    await fetch(`${API_URL}/courses/${id}`, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ grade_index: parseInt(newGradeIndex) })
    });
}

function renderCourses() {
    const listDiv = document.getElementById("courseList");
    listDiv.innerHTML = ""; // Clear current list

    // Sort by semester
    coursesData.sort((a, b) => a.semester - b.semester);

    coursesData.forEach(course => {
        const gradeText = gradeLabels[course.grade_index];
        const color = gradeText === 'F' ? '#e74c3c' : '#e67e22';

        const row = document.createElement("div");
        row.className = "course-row";
        row.innerHTML = `
            <div class="course-info">Sem ${course.semester}: ${course.name} (${course.credits}Cr)</div>
            <div class="slider-container">
                <input type="range" min="0" max="6" value="${course.grade_index}" 
                       oninput="updateGrade(${course.id}, this.value)">
            </div>
            <div class="grade-label" id="grade-label-${course.id}" style="color: ${color};">${gradeText}</div>
            <button class="delete-btn" onclick="deleteCourse(${course.id})">❌</button>
        `;
        listDiv.appendChild(row);
    });
}

function calculateCGPA() {
    let totalPoints = 0;
    let totalCredits = 0;

    coursesData.forEach(course => {
        const points = gradePoints[course.grade_index];
        totalPoints += (points * course.credits);
        totalCredits += course.credits;
    });

    const cgpa = totalCredits > 0 ? (totalPoints / totalCredits).toFixed(2) : "0.00";
    document.getElementById("overallCgpa").innerText = cgpa;
}