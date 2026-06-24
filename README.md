# College ERP System (Odoo 18)

A production-grade, full-stack Enterprise Resource Planning (ERP) system designed to manage the entire student lifecycle from initial admission to final graduation[cite: 2]. Developed natively on **Odoo 18** and **Python 3.12** using an Agile Scrum development methodology[cite: 2].

## 🚀 Key Achievements
* **Sole Architecture & Implementation:** Built the entire platform from scratch, engineering 14 interconnected enterprise modules and 25+ data models over a rigorous 20-week sprint cycle[cite: 2].
* **Performance Enhancements:** Improved administrative data processing efficiency by **40%** across a database of 500+ active student records[cite: 2].
* **Hardware Integration:** Engineered an automated QR and NFC-based tracking system, successfully reducing manual attendance tracking effort by **80%**[cite: 2].
* **Algorithmic Automation:** Formulated automated academic engine workflows to compute SGPA and CGPA metrics, eliminating manual calculations for 10+ exam cycles annually[cite: 2].

---

## 🛠️ Module Architecture Breakdown
The ecosystem consists of 14 core modules designed under strict MVC architecture guidelines[cite: 2]:
1. **Admission:** Handles candidate filtering, onboarding, and document verification workflows[cite: 2].
2. **Student & Faculty Profile:** Core master registries using role-based access control (RBAC)[cite: 2].
3. **Attendance:** Live QR-code scanning and NFC hardware tracking controllers[cite: 2].
4. **Examination:** Automated grading systems, mark sheet processing, and GPA generation engines[cite: 2].
5. **Fee Management:** Smart ledger tracking supporting multi-mode payment entry validation[cite: 2].
6. **Payroll:** Faculty salary structure automation and transactional accounting logging[cite: 2].
7. **Library Management:** Catalog books, track dynamic issue/return constraints, and calculate penalty fines[cite: 2].
8. **Hostel & Transport:** Resource allocation logs, room capacities, and route mapping infrastructure[cite: 2].
9. **Notice Board:** Broadcast announcements across individual user dashboards dynamically[cite: 2].

---

## 💻 Tech Stack & Engineering Core
* **Framework:** Odoo 18 (Odoo ORM, Web Client Architecture)[cite: 2]
* **Backend:** Python 3.12, PostgreSQL (Database Modeling & Optimization)[cite: 2]
* **Frontend:** XML, JavaScript, SCSS, QWeb (Dynamic PDF Reporting Engine)[cite: 2]
* **Data Security:** Complete backend constraint validation (`@api.constrains`) combined with strict Record Rules (`ir.model.access.csv`)[cite: 2].

---

## ⚙️ Local Installation & Setup

### 1. Clone the Module
Navigate to your custom addons directory and download this module:
```bash
git clone [https://github.com/Harshil-Mistry027/College-ERP-System.git](https://github.com/Harshil-Mistry027/College-ERP-System.git) student_management
