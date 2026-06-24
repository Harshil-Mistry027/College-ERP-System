{
    'name': 'College ERP System',
    'version': '2.1',
    'category': 'Education',
    'license': 'LGPL-3',
    'depends': ['base', 'web', 'mail'],

    'data': [

        # SECURITY
        'security/security.xml',
        'security/ir.model.access.csv',

        # DATA
        'data/ir_sequence_data.xml',
        'data/cron.xml',

        # REPORTS (LOAD FIRST)
        'reports/student_nfc_card_report.xml',
        'reports/faculty_nfc_card_report.xml',
        'reports/exam_marksheet.xml',
        'reports/exam_report.xml',
        'reports/student_profile_report.xml',
        'reports/fee_receipt_report.xml',
        'reports/faculty_attendance_report.xml',

        # WIZARDS
        'wizard/wizard_views.xml',
        'views/result_search_wizard_views.xml',

        # CORE VIEWS
        'views/admission_letter_report.xml',
        'views/subject_dept_action.xml',
        'views/student_views.xml',
        'views/faculty_views.xml',
        'views/department_views.xml',

        # FACULTY ATTENDANCE
        'views/faculty_scan.xml',
        'views/faculty_attendance_views.xml',

        # ACADEMIC
        'views/exam_views.xml',
        'views/timetable_safe_delete_action.xml',
        'views/timetable_views.xml',

        # STUDENT ATTENDANCE
        'views/student_attendance_views.xml',
        'views/student_attendance_dashboard.xml',
        'views/student_attendance_report.xml',

        # FEES
        'views/fee_type_views.xml',
        'views/student_fee_views.xml',

        # MENU
        'views/college_config_views.xml',
        'views/student_menu.xml',

        # WEBSITE
        'views/student_profile_template.xml',

        # ADMISSIONS
        'views/admission_views.xml',

        # NOTICE BOARD
        'views/notice_board_views.xml',

        # PAYROLL
        'views/payroll_views.xml',

        # LIBRARY
        'views/library_views.xml',

        # HOSTEL & TRANSPORT
        'views/hostel_transport_views.xml',
    ],

    "assets": {
        "web.assets_backend": [
            'student_management/static/src/css/student.css',
            'student_management/static/src/css/faculty_dashboard.css',
            'student_management/static/src/css/department.css',
            'student_management/static/src/lib/chart.js',
            'student_management/static/src/lib/jsQR.js',
            'student_management/static/src/js/department_card_view.js',
            'student_management/static/src/js/timetable_calendar_view.js',
            'student_management/static/src/js/subject_dept_view.js',
            'student_management/static/src/js/qr_scanner.js',
            'student_management/static/src/js/faculty_dashboard.js',
            'student_management/static/src/xml/faculty_dashboard.xml',
            'student_management/static/src/js/student_dashboard.js',
            'student_management/static/src/xml/qr_scanner_template.xml',
            'student_management/static/src/xml/student_dashboard.xml',
        ],
    },

    'images': ['static/description/icon.png'],

    'installable': True,
    'application': True,
}