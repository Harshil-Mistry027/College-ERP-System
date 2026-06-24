from odoo import models
from collections import defaultdict


class StudentAttendanceReport(models.AbstractModel):
    _name = 'report.student_management.attendance_report'
    _description = 'Student Attendance Report'

    def _get_report_values(self, docids, data=None):
        students = self.env['student.student'].browse(docids)
        return {
            'docs': students,
            'get_semester_report': self._get_semester_report,
        }

    def _get_semester_report(self, student):
        """
        Returns list of semesters each containing:
        - semester label
        - subjects with lecture-wise dates and overall stats
        - overall semester percentage
        """
        filter_sem = student.filter_semester
        current_sem = student.current_semester

        # Determine which semesters to include
        if filter_sem:
            semesters_to_show = [filter_sem]
        elif current_sem:
            semesters_to_show = [str(i) for i in range(1, int(current_sem) + 1)]
        else:
            # all semesters that have records
            semesters_to_show = list(set(
                student.attendance_line_ids.mapped('semester')
            ))
            semesters_to_show = sorted([s for s in semesters_to_show if s])

        sem_labels = {
            '1': 'Semester 1', '2': 'Semester 2',
            '3': 'Semester 3', '4': 'Semester 4',
            '5': 'Semester 5', '6': 'Semester 6',
            '7': 'Semester 7', '8': 'Semester 8',
        }

        result = []

        for sem in semesters_to_show:
            lines = student.attendance_line_ids.filtered(
                lambda l: l.semester == sem
            ).sorted(key=lambda l: (l.subject_id.name or '', l.date))

            if not lines:
                continue

            # Group by subject
            subject_map = defaultdict(list)
            for line in lines:
                subj = line.subject_id.name or 'Unknown'
                subject_map[subj].append(line)

            subjects = []
            total_present_all = 0
            total_lectures_all = 0

            for subj_name, subj_lines in sorted(subject_map.items()):
                lectures = []
                for line in sorted(subj_lines, key=lambda l: l.date):
                    lectures.append({
                        'date': line.date.strftime('%d/%m/%Y') if line.date else '',
                        'status': line.status,
                    })

                present = sum(1 for l in subj_lines if l.status == 'present')
                total = len(subj_lines)
                absent = total - present
                pct = round((present / total * 100), 2) if total else 0

                total_present_all += present
                total_lectures_all += total

                subjects.append({
                    'name': subj_name,
                    'lectures': lectures,
                    'present': present,
                    'absent': absent,
                    'total': total,
                    'percentage': pct,
                })

            overall_pct = round(
                (total_present_all / total_lectures_all * 100), 2
            ) if total_lectures_all else 0

            is_current = (sem == current_sem)

            result.append({
                'semester': sem_labels.get(sem, f'Semester {sem}'),
                'is_current': is_current,
                'subjects': subjects,
                'total_present': total_present_all,
                'total_lectures': total_lectures_all,
                'overall_percentage': overall_pct,
            })

        return result