import sys
import sqlite3
from PyQt5.QtWidgets import (QApplication, QWidget, QVBoxLayout, QHBoxLayout, 
                             QLabel, QSlider, QLineEdit, QSpinBox, QPushButton, 
                             QScrollArea, QFrame, QMessageBox, QTabWidget, QComboBox)
from PyQt5.QtCore import Qt

class MultiSemGPATool(QWidget):
    def __init__(self):
        super().__init__()
        # Grade mappings
        self.grade_points = [0, 5, 6, 7, 8, 9, 10]
        self.grade_labels = ['F', 'E', 'D', 'C', 'B', 'A', 'S']
        
        self.total_semesters = 8
        # Store data as: {sem_num: [(db_id, slider, credits), ...]}
        self.semester_data = {i: [] for i in range(1, self.total_semesters + 1)}
        
        self.semester_layouts = {}
        self.sgpa_labels = {}
        
        # Initialize Database
        self.init_db()
        
        # Initialize UI
        self.initUI()
        
        # Load previous data
        self.load_data()

    def init_db(self):
        """Creates the database and table if they don't exist."""
        self.conn = sqlite3.connect('gpa_data.db')
        self.cursor = self.conn.cursor()
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS courses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                semester INTEGER,
                name TEXT,
                credits INTEGER,
                grade_index INTEGER
            )
        ''')
        self.conn.commit()

    def initUI(self):
        self.setWindowTitle('Comprehensive CGPA Tracker (Auto-Saving)')
        self.setGeometry(300, 300, 600, 600)
        
        main_layout = QVBoxLayout()

        # --- Top Section: Add Course Controls ---
        add_layout = QHBoxLayout()
        
        self.course_name_input = QLineEdit(self)
        self.course_name_input.setPlaceholderText("Course Name (e.g., MAT1003)")
        
        self.credit_input = QSpinBox(self)
        self.credit_input.setRange(1, 6)
        self.credit_input.setPrefix("Cr: ")
        self.credit_input.setFixedWidth(70)

        self.sem_selector = QComboBox(self)
        for i in range(1, self.total_semesters + 1):
            self.sem_selector.addItem(f"Sem {i}")
        
        add_btn = QPushButton("Add Course", self)
        add_btn.setStyleSheet("background-color: #3498db; color: white; font-weight: bold;")
        add_btn.clicked.connect(self.handle_add_course)

        add_layout.addWidget(self.course_name_input)
        add_layout.addWidget(self.credit_input)
        add_layout.addWidget(self.sem_selector)
        add_layout.addWidget(add_btn)
        
        main_layout.addLayout(add_layout)
        
        line = QFrame()
        line.setFrameShape(QFrame.HLine)
        line.setFrameShadow(QFrame.Sunken)
        main_layout.addWidget(line)

        # --- Middle Section: Tabbed Semesters ---
        self.tabs = QTabWidget()
        
        for sem in range(1, self.total_semesters + 1):
            tab = QWidget()
            tab_layout = QVBoxLayout(tab)
            
            scroll_area = QScrollArea()
            scroll_area.setWidgetResizable(True)
            scroll_content = QWidget()
            courses_layout = QVBoxLayout(scroll_content)
            courses_layout.setAlignment(Qt.AlignTop)
            
            self.semester_layouts[sem] = courses_layout
            
            scroll_area.setWidget(scroll_content)
            tab_layout.addWidget(scroll_area)
            
            sgpa_label = QLabel(f"Semester {sem} SGPA: 0.00")
            sgpa_label.setStyleSheet("font-size: 16px; font-weight: bold; color: #f39c12; margin-top: 5px;")
            sgpa_label.setAlignment(Qt.AlignRight)
            self.sgpa_labels[sem] = sgpa_label
            tab_layout.addWidget(sgpa_label)
            
            self.tabs.addTab(tab, f"Sem {sem}")
            
        main_layout.addWidget(self.tabs)

        # --- Bottom Section: Overall CGPA Display ---
        self.cgpa_label = QLabel("Cumulative CGPA: 0.00")
        self.cgpa_label.setStyleSheet("font-size: 24px; font-weight: bold; color: #2ecc71; margin-top: 10px; margin-bottom: 10px;")
        self.cgpa_label.setAlignment(Qt.AlignCenter)
        main_layout.addWidget(self.cgpa_label)

        self.setLayout(main_layout)

    def load_data(self):
        """Fetches data from SQLite and populates the UI."""
        self.cursor.execute("SELECT id, semester, name, credits, grade_index FROM courses")
        rows = self.cursor.fetchall()
        
        for row in rows:
            db_id, sem_num, name, credits, grade_index = row
            self.build_course_ui(db_id, sem_num, name, credits, grade_index)
            
        self.calculate_all_gpas()

    def handle_add_course(self):
        """Saves new course to database, then builds the UI."""
        name = self.course_name_input.text().strip()
        credits = self.credit_input.value()
        sem_num = self.sem_selector.currentIndex() + 1 

        if not name:
            QMessageBox.warning(self, "Input Error", "Please enter a course name.")
            return

        # Default grade index is 6 ('S' grade)
        default_grade = 6 

        # 1. Insert into Database
        self.cursor.execute('''
            INSERT INTO courses (semester, name, credits, grade_index)
            VALUES (?, ?, ?, ?)
        ''', (sem_num, name, credits, default_grade))
        self.conn.commit()
        
        # Get the ID of the newly inserted row
        db_id = self.cursor.lastrowid

        # 2. Build the UI
        self.build_course_ui(db_id, sem_num, name, credits, default_grade)
        
        self.tabs.setCurrentIndex(sem_num - 1)
        self.course_name_input.clear()
        self.calculate_all_gpas()

    def build_course_ui(self, db_id, sem_num, name, credits, grade_index):
        """Creates the visual elements for a course."""
        row_widget = QWidget()
        row_layout = QHBoxLayout(row_widget)
        row_layout.setContentsMargins(0, 5, 0, 5)
        
        label = QLabel(f"{name} ({credits} Cr):")
        label.setFixedWidth(160)
        
        slider = QSlider(Qt.Horizontal)
        slider.setMinimum(0)
        slider.setMaximum(6)
        slider.setValue(grade_index)
        slider.setTickPosition(QSlider.TicksBelow)
        slider.setTickInterval(1)
        
        grade_val = QLabel(self.grade_labels[grade_index])
        grade_val.setFixedWidth(30)
        
        # Set initial color based on loaded grade
        if self.grade_labels[grade_index] == 'F':
            grade_val.setStyleSheet("font-weight: bold; color: #e74c3c; font-size: 14px;")
        else:
            grade_val.setStyleSheet("font-weight: bold; color: #e67e22; font-size: 14px;")

        remove_btn = QPushButton("❌")
        remove_btn.setFixedSize(30, 30)
        remove_btn.setStyleSheet("""
            QPushButton { color: #e74c3c; font-weight: bold; border: none; font-size: 14px; }
            QPushButton:hover { color: #c0392b; }
        """)

        course_data = (db_id, slider, credits)

        # Connect signals
        slider.valueChanged.connect(lambda val, g=grade_val: self.update_grade_text(val, g))
        slider.valueChanged.connect(lambda val, i=db_id: self.update_db_grade(i, val)) # Save slider moves to DB
        slider.valueChanged.connect(self.calculate_all_gpas)
        
        remove_btn.clicked.connect(lambda _, w=row_widget, s=sem_num, d=course_data: self.remove_course(w, s, d))

        row_layout.addWidget(label)
        row_layout.addWidget(slider)
        row_layout.addWidget(grade_val)
        row_layout.addWidget(remove_btn)
        
        self.semester_layouts[sem_num].addWidget(row_widget)
        self.semester_data[sem_num].append(course_data)

    def update_db_grade(self, db_id, new_grade_index):
        """Updates the database whenever a slider is moved."""
        self.cursor.execute('''
            UPDATE courses SET grade_index = ? WHERE id = ?
        ''', (new_grade_index, db_id))
        self.conn.commit()

    def remove_course(self, row_widget, sem_num, course_data):
        db_id, slider, credits = course_data
        
        # 1. Remove from Database
        self.cursor.execute("DELETE FROM courses WHERE id = ?", (db_id,))
        self.conn.commit()

        # 2. Remove from UI Layout
        self.semester_layouts[sem_num].removeWidget(row_widget)
        row_widget.deleteLater() 
        
        # 3. Remove from internal calculation list
        if course_data in self.semester_data[sem_num]:
            self.semester_data[sem_num].remove(course_data)
            
        self.calculate_all_gpas()

    def update_grade_text(self, index, label):
        text = self.grade_labels[index]
        label.setText(text)
        if text == 'F':
            label.setStyleSheet("font-weight: bold; color: #e74c3c; font-size: 14px;")
        else:
            label.setStyleSheet("font-weight: bold; color: #e67e22; font-size: 14px;")

    def calculate_all_gpas(self):
        total_cgpa_points = 0
        total_cgpa_credits = 0
        
        for sem in range(1, self.total_semesters + 1):
            sem_points = 0
            sem_credits = 0
            
            # Note: course_data is now (db_id, slider, credits)
            for db_id, slider, credits in self.semester_data[sem]:
                points = self.grade_points[slider.value()]
                sem_points += (points * credits)
                sem_credits += credits
                
            if sem_credits > 0:
                sgpa = sem_points / sem_credits
                self.sgpa_labels[sem].setText(f"Semester {sem} SGPA: {sgpa:.2f}")
            else:
                self.sgpa_labels[sem].setText(f"Semester {sem} SGPA: 0.00")
                
            total_cgpa_points += sem_points
            total_cgpa_credits += sem_credits
            
        if total_cgpa_credits > 0:
            cgpa = total_cgpa_points / total_cgpa_credits
            self.cgpa_label.setText(f"Cumulative CGPA: {cgpa:.2f}")
        else:
            self.cgpa_label.setText("Cumulative CGPA: 0.00")

    def closeEvent(self, event):
        """Ensure the database connection closes cleanly when the app exits."""
        self.conn.close()
        event.accept()

if __name__ == '__main__':
    app = QApplication(sys.argv)
    ex = MultiSemGPATool()
    ex.show()
    sys.exit(app.exec_())