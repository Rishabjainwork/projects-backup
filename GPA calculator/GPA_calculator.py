import sys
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
        # Dictionary to store course data per semester: {sem_num: [(slider, credits), ...]}
        self.semester_data = {i: [] for i in range(1, self.total_semesters + 1)}
        
        # Dictionaries to store UI elements for easy updating
        self.semester_layouts = {}
        self.sgpa_labels = {}
        
        self.initUI()

    def initUI(self):
        self.setWindowTitle('Comprehensive CGPA & SGPA Simulator')
        self.setGeometry(300, 300, 600, 600) # Made slightly wider to fit the delete button
        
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
        add_btn.clicked.connect(self.add_course)

        add_layout.addWidget(self.course_name_input)
        add_layout.addWidget(self.credit_input)
        add_layout.addWidget(self.sem_selector)
        add_layout.addWidget(add_btn)
        
        main_layout.addLayout(add_layout)
        
        # Divider Line
        line = QFrame()
        line.setFrameShape(QFrame.HLine)
        line.setFrameShadow(QFrame.Sunken)
        main_layout.addWidget(line)

        # --- Middle Section: Tabbed Semesters ---
        self.tabs = QTabWidget()
        
        for sem in range(1, self.total_semesters + 1):
            tab = QWidget()
            tab_layout = QVBoxLayout(tab)
            
            # Scroll area for courses in this semester
            scroll_area = QScrollArea()
            scroll_area.setWidgetResizable(True)
            scroll_content = QWidget()
            courses_layout = QVBoxLayout(scroll_content)
            courses_layout.setAlignment(Qt.AlignTop)
            
            # Store the layout so we can add/remove courses to it later
            self.semester_layouts[sem] = courses_layout
            
            scroll_area.setWidget(scroll_content)
            tab_layout.addWidget(scroll_area)
            
            # SGPA Label for this specific semester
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

    def add_course(self):
        name = self.course_name_input.text().strip()
        credits = self.credit_input.value()
        sem_num = self.sem_selector.currentIndex() + 1 

        if not name:
            QMessageBox.warning(self, "Input Error", "Please enter a course name.")
            return

        row_widget = QWidget()
        row_layout = QHBoxLayout(row_widget)
        row_layout.setContentsMargins(0, 5, 0, 5)
        
        label = QLabel(f"{name} ({credits} Cr):")
        label.setFixedWidth(160)
        
        slider = QSlider(Qt.Horizontal)
        slider.setMinimum(0)
        slider.setMaximum(6)
        slider.setValue(6) # Default to 'S'
        slider.setTickPosition(QSlider.TicksBelow)
        slider.setTickInterval(1)
        
        grade_val = QLabel("S")
        grade_val.setFixedWidth(30)
        grade_val.setStyleSheet("font-weight: bold; color: #e67e22; font-size: 14px;")

        # --- New: Delete Button ---
        remove_btn = QPushButton("❌")
        remove_btn.setFixedSize(30, 30)
        remove_btn.setStyleSheet("""
            QPushButton { color: #e74c3c; font-weight: bold; border: none; font-size: 14px; }
            QPushButton:hover { color: #c0392b; }
        """)

        # Store course data tuple so we can reference it for deletion
        course_data = (slider, credits)

        # Connect signals
        slider.valueChanged.connect(lambda val, g=grade_val: self.update_grade_text(val, g))
        slider.valueChanged.connect(self.calculate_all_gpas)
        
        # Pass the specific row widget, semester number, and data tuple to the remove function
        remove_btn.clicked.connect(lambda _, w=row_widget, s=sem_num, d=course_data: self.remove_course(w, s, d))

        row_layout.addWidget(label)
        row_layout.addWidget(slider)
        row_layout.addWidget(grade_val)
        row_layout.addWidget(remove_btn) # Add delete button to the end of the row
        
        self.semester_layouts[sem_num].addWidget(row_widget)
        self.semester_data[sem_num].append(course_data)
        
        self.tabs.setCurrentIndex(sem_num - 1)
        
        self.course_name_input.clear()
        self.calculate_all_gpas()

    def remove_course(self, row_widget, sem_num, course_data):
        # 1. Remove the widget from the visual layout
        self.semester_layouts[sem_num].removeWidget(row_widget)
        row_widget.deleteLater() # Safely destroy the UI elements
        
        # 2. Remove the data from our background calculation list
        if course_data in self.semester_data[sem_num]:
            self.semester_data[sem_num].remove(course_data)
            
        # 3. Recalculate everything now that the course is gone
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
            
            for slider, credits in self.semester_data[sem]:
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

if __name__ == '__main__':
    app = QApplication(sys.argv)
    ex = MultiSemGPATool()
    ex.show()
    sys.exit(app.exec_())