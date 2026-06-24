from odoo import models, fields, api
from odoo.exceptions import ValidationError, UserError
import re


# ══════════════════════════════════════════════════════════════════
#  HOSTEL
# ══════════════════════════════════════════════════════════════════

class HostelBuilding(models.Model):
    _name = 'hostel.building'
    _description = 'Hostel Building'
    _rec_name = 'name'

    name = fields.Char(string="Building Name", required=True)
    hostel_type = fields.Selection([
        ('boys', "Boys' Hostel"),
        ('girls', "Girls' Hostel"),
        ('co_ed', 'Co-Ed Hostel'),
    ], string="Type", required=True, default='boys')
    total_rooms = fields.Integer(string="Total Rooms", compute="_compute_rooms")
    warden_name = fields.Char(string="Warden Name")
    warden_phone = fields.Char(string="Warden Phone")
    room_ids = fields.One2many('hostel.room', 'building_id', string="Rooms")

    def _compute_rooms(self):
        for rec in self:
            rec.total_rooms = len(rec.room_ids)

    @api.constrains('warden_name')
    def _check_warden_name(self):
        for rec in self:
            if rec.warden_name:
                if not re.match(r"^[A-Za-z\s\.\'\-]+$", rec.warden_name.strip()):
                    raise ValidationError("Warden Name can only contain letters, spaces, dots, apostrophes, and hyphens.")

    @api.constrains('warden_phone')
    def _check_warden_phone(self):
        for rec in self:
            if rec.warden_phone:
                digits = re.sub(r'[\s\-\+\(\)]', '', rec.warden_phone)
                if not digits.isdigit():
                    raise ValidationError("Warden Phone must contain only digits.")
                if len(digits) < 10 or len(digits) > 15:
                    raise ValidationError("Warden Phone must be between 10 and 15 digits.")

    @api.model
    def action_generate_sample_hostels(self):
        """
        Generate 4 hostel buildings (2 Boys + 2 Girls), each with 10 rooms
        across 2 floors, and allot students from the student master.
        Skips if building name already exists.
        """
        from datetime import date, timedelta

        # ── BUILDING DEFINITIONS ─────────────────────────────────────────────
        # (name, type, warden_name, warden_phone, rooms)
        # rooms: (room_number, floor, room_type, capacity, monthly_rent)
        BUILDINGS = [
            (
                'Shyamji Boys Hostel', 'boys', 'Mr. Ramesh Patel', '9810001001',
                [
                    ('B101', 1, 'single',    1, 3500.0),
                    ('B102', 1, 'double',    2, 2800.0),
                    ('B103', 1, 'double',    2, 2800.0),
                    ('B104', 1, 'triple',    3, 2200.0),
                    ('B105', 1, 'triple',    3, 2200.0),
                    ('B201', 2, 'single',    1, 3500.0),
                    ('B202', 2, 'double',    2, 2800.0),
                    ('B203', 2, 'double',    2, 2800.0),
                    ('B204', 2, 'triple',    3, 2200.0),
                    ('B205', 2, 'dormitory', 6, 1500.0),
                ],
            ),
            (
                'Vivekanand Boys Hostel', 'boys', 'Mr. Suresh Shah', '9810001002',
                [
                    ('V101', 1, 'single',    1, 3500.0),
                    ('V102', 1, 'double',    2, 2800.0),
                    ('V103', 1, 'double',    2, 2800.0),
                    ('V104', 1, 'triple',    3, 2200.0),
                    ('V105', 1, 'triple',    3, 2200.0),
                    ('V201', 2, 'single',    1, 3500.0),
                    ('V202', 2, 'double',    2, 2800.0),
                    ('V203', 2, 'double',    2, 2800.0),
                    ('V204', 2, 'triple',    3, 2200.0),
                    ('V205', 2, 'dormitory', 6, 1500.0),
                ],
            ),
            (
                'Saraswati Girls Hostel', 'girls', 'Ms. Kavita Mehta', '9810001003',
                [
                    ('G101', 1, 'single',    1, 3800.0),
                    ('G102', 1, 'double',    2, 3000.0),
                    ('G103', 1, 'double',    2, 3000.0),
                    ('G104', 1, 'triple',    3, 2400.0),
                    ('G105', 1, 'triple',    3, 2400.0),
                    ('G201', 2, 'single',    1, 3800.0),
                    ('G202', 2, 'double',    2, 3000.0),
                    ('G203', 2, 'double',    2, 3000.0),
                    ('G204', 2, 'triple',    3, 2400.0),
                    ('G205', 2, 'dormitory', 6, 1600.0),
                ],
            ),
            (
                'Laxmibai Girls Hostel', 'girls', 'Ms. Priya Desai', '9810001004',
                [
                    ('L101', 1, 'single',    1, 3800.0),
                    ('L102', 1, 'double',    2, 3000.0),
                    ('L103', 1, 'double',    2, 3000.0),
                    ('L104', 1, 'triple',    3, 2400.0),
                    ('L105', 1, 'triple',    3, 2400.0),
                    ('L201', 2, 'single',    1, 3800.0),
                    ('L202', 2, 'double',    2, 3000.0),
                    ('L203', 2, 'double',    2, 3000.0),
                    ('L204', 2, 'triple',    3, 2400.0),
                    ('L205', 2, 'dormitory', 6, 1600.0),
                ],
            ),
        ]

        # ── STUDENTS ─────────────────────────────────────────────────────────
        BOYS = [
            'Joy Patel', 'Arjun Mehta', 'Neil Desai', 'Het Mistry', 'Mohit Shah',
            'Sam Wilson', 'Kunal Patel', 'Rohan Shah', 'Harshil Mistry', 'Jash Prajapati',
            'Aarav Patel', 'Shaurya Trivedi', 'Arjun Mistry', 'Aarav Desai', 'Reyansh Desai',
            'Aditya Joshi', 'Shaurya Desai', 'Aditya Rana', 'Vivaan Patel', 'Vihaan Trivedi',
            'Aditya Mistry', 'Arjun Shah', 'Shaurya Shah', 'Vivaan Shah', 'Aditya Shah',
            'Reyansh Rana', 'Atharva Shah', 'Shaurya Bhatt', 'Reyansh Trivedi', 'Aditya Patel',
            'Ishaan Desai', 'Shaurya Mehta', 'Arjun Prajapati', 'Reyansh Prajapati', 'Vihaan Desai',
            'Vivaan Joshi', 'Vivaan Rana', 'Reyansh Bhatt', 'Vivaan Trivedi', 'Shaurya Mistry',
            'Shaurya Patel', 'Atharva Patel', 'Atharva Bhatt', 'Ishaan Mehta', 'Vihaan Shah',
            'Aarav Mistry', 'Aarav Mehta', 'Aarav Joshi',
        ]
        GIRLS = [
            'Riya Shah', 'Priya Joshi', "Jacklien D'Souza", 'Sneha Mehta', 'Anjali Desai',
            'Pooja Mehta', 'Nidhi Joshi', 'Rashi Patel', 'Smriti Rana', 'Tanvi Patel',
            'Ananya Patel', 'Myra Bhatt', 'Saanvi Desai', 'Krishna Desai', 'Meera Trivedi',
            'Krishna Joshi', 'Ananya Mehta', 'Krishna Trivedi', 'Myra Prajapati', 'Krishna Prajapati',
            'Meera Bhatt', 'Navya Prajapati', 'Ananya Bhatt', 'Diya Mehta', 'Aadhya Joshi',
            'Krishna Bhatt', 'Diya Desai', 'Myra Desai', 'Kiara Desai', 'Kiara Mehta',
            'Navya Trivedi', 'Ananya Trivedi', 'Saanvi Patel', 'Saanvi Prajapati', 'Myra Trivedi',
            'Riya Mistry', 'Navya Rana', 'Krishna Mistry', 'Myra Mehta', 'Ananya Mistry',
            'Navya Joshi', 'Diya Joshi', 'Kiara Shah', 'Krishna Mehta', 'Meera Rana',
            'Riya Desai', 'Riya Rana', 'Meera Joshi', 'Riya Patel', 'Navya Shah',
        ]

        # Which rooms get allotments and how many students per room
        # Index maps to room index (0-9) in each building
        # Value = number of students to allot (0 = leave empty/available)
        # Rooms: 0=single(1), 1=double(2), 2=double(2), 3=triple(3), 4=triple(3),
        #        5=single(1), 6=double(2), 7=double(2), 8=triple(3), 9=dorm(6)
        # B1 allotment plan: fill most rooms, leave room 2 and 7 partially empty
        BUILDING_ALLOTMENTS = [
            # Shyamji Boys: 1+2+1+3+2+1+2+1+2+4 = 19 students
            [1, 2, 1, 3, 2, 1, 2, 1, 2, 4],
            # Vivekanand Boys: 1+2+2+2+1+0+1+2+3+3 = 17 students
            [1, 2, 2, 2, 1, 0, 1, 2, 3, 3],
            # Saraswati Girls: 1+2+1+3+2+1+2+1+2+4 = 19 students
            [1, 2, 1, 3, 2, 1, 2, 1, 2, 4],
            # Laxmibai Girls: 1+2+2+2+1+0+1+2+3+3 = 17 students
            [1, 2, 2, 2, 1, 0, 1, 2, 3, 3],
        ]

        Room = self.env['hostel.room']
        Allotment = self.env['hostel.allotment']
        allot_date = date.today() - timedelta(days=90)

        buildings_created = 0
        rooms_created = 0
        allotments_created = 0
        skipped = 0

        boy_idx = 0
        girl_idx = 0

        for b_idx, (bname, btype, warden, wphone, room_defs) in enumerate(BUILDINGS):

            # Skip if building already exists
            if self.search([('name', '=', bname)], limit=1):
                skipped += 1
                continue

            building = self.create({
                'name': bname,
                'hostel_type': btype,
                'warden_name': warden,
                'warden_phone': wphone,
            })
            buildings_created += 1

            allot_plan = BUILDING_ALLOTMENTS[b_idx]
            student_pool = BOYS if btype == 'boys' else GIRLS
            student_idx_ref = [boy_idx] if btype == 'boys' else [girl_idx]

            for r_idx, (rnum, floor, rtype, cap, rent) in enumerate(room_defs):
                room = Room.create({
                    'building_id': building.id,
                    'room_number': rnum,
                    'floor': floor,
                    'room_type': rtype,
                    'capacity': cap,
                    'monthly_rent': rent,
                })
                rooms_created += 1

                # Allot students to this room
                n_allot = allot_plan[r_idx]
                for _ in range(n_allot):
                    sidx = student_idx_ref[0]
                    if sidx >= len(student_pool):
                        break
                    sname = student_pool[sidx]
                    student_idx_ref[0] += 1

                    student = self.env['student.student'].search(
                        [('name', '=', sname)], limit=1
                    )
                    if not student:
                        continue

                    # Skip if student already has an active allotment
                    existing = Allotment.search([
                        ('student_id', '=', student.id),
                        ('state', '=', 'active'),
                    ], limit=1)
                    if existing:
                        continue

                    Allotment.create({
                        'student_id': student.id,
                        'room_id': room.id,
                        'allotment_date': allot_date,
                        'state': 'active',
                    })
                    allotments_created += 1

            # Update global student index
            if btype == 'boys':
                boy_idx = student_idx_ref[0]
            else:
                girl_idx = student_idx_ref[0]

        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': 'Hostel Data Generated',
                'message': (
                    f'{buildings_created} buildings, {rooms_created} rooms, '
                    f'{allotments_created} allotments created. '
                    f'{skipped} building(s) skipped (already exist).'
                ),
                'type': 'success',
                'sticky': False,
            }
        }


class HostelRoom(models.Model):
    _name = 'hostel.room'
    _description = 'Hostel Room'
    _rec_name = 'room_number'

    room_number = fields.Char(string="Room Number", required=True)
    building_id = fields.Many2one(
        'hostel.building', string="Building", required=True, ondelete='cascade'
    )
    capacity = fields.Integer(string="Capacity", default=2)
    room_type = fields.Selection([
        ('single', 'Single'), ('double', 'Double'),
        ('triple', 'Triple'), ('dormitory', 'Dormitory'),
    ], string="Room Type", default='double')
    floor = fields.Integer(string="Floor", default=0)
    monthly_rent = fields.Float(string="Monthly Rent")
    allotment_ids = fields.One2many('hostel.allotment', 'room_id', string="Allotments")
    occupancy = fields.Integer(
        string="Current Occupancy", compute="_compute_occupancy", store=True
    )
    available_beds = fields.Integer(
        string="Available Beds", compute="_compute_occupancy", store=True
    )
    status = fields.Selection([
        ('available', 'Available'), ('full', 'Full'), ('maintenance', 'Maintenance'),
    ], string="Status", compute="_compute_occupancy", store=True)

    @api.depends('allotment_ids', 'allotment_ids.state', 'capacity')
    def _compute_occupancy(self):
        for rec in self:
            active = len(rec.allotment_ids.filtered(lambda a: a.state == 'active'))
            rec.occupancy = active
            rec.available_beds = max(0, rec.capacity - active)
            if active >= rec.capacity:
                rec.status = 'full'
            else:
                rec.status = 'available'

    @api.constrains('room_number')
    def _check_room_number(self):
        for rec in self:
            if not rec.room_number or not rec.room_number.strip():
                raise ValidationError("Room Number is required.")

    @api.constrains('capacity')
    def _check_room_capacity(self):
        for rec in self:
            if rec.capacity <= 0:
                raise ValidationError("Room Capacity must be greater than 0.")
            if rec.capacity > 20:
                raise ValidationError("Room Capacity cannot exceed 20.")

    @api.constrains('monthly_rent')
    def _check_monthly_rent(self):
        for rec in self:
            if rec.monthly_rent < 0:
                raise ValidationError("Monthly Rent cannot be negative.")

    @api.constrains('floor')
    def _check_floor(self):
        for rec in self:
            if rec.floor < 0:
                raise ValidationError("Floor number cannot be negative.")
            if rec.floor > 50:
                raise ValidationError("Floor number seems too high (max 50).")


class HostelAllotment(models.Model):
    _name = 'hostel.allotment'
    _description = 'Hostel Room Allotment'
    _rec_name = 'display_name'
    _order = 'allotment_date desc'

    display_name = fields.Char(
        string="Reference", compute="_compute_display_name", store=True
    )
    student_id = fields.Many2one(
        'student.student', string="Student", required=True
    )
    room_id = fields.Many2one(
        'hostel.room', string="Room", required=True
    )
    building_id = fields.Many2one(
        'hostel.building', related='room_id.building_id', store=True
    )
    allotment_date = fields.Date(
        string="Allotment Date", default=fields.Date.today
    )
    vacate_date = fields.Date(string="Vacate Date")
    state = fields.Selection([
        ('active', 'Active'), ('vacated', 'Vacated'),
    ], string="Status", default='active')
    monthly_rent = fields.Float(
        related='room_id.monthly_rent', string="Monthly Rent", store=True
    )
    remarks = fields.Text(string="Remarks")

    @api.depends('student_id', 'room_id')
    def _compute_display_name(self):
        for rec in self:
            rec.display_name = f"{rec.student_id.name or ''} → Room {rec.room_id.room_number or ''}"

    @api.constrains('student_id')
    def _check_duplicate_allotment(self):
        for rec in self:
            existing = self.search([
                ('student_id', '=', rec.student_id.id),
                ('state', '=', 'active'),
                ('id', '!=', rec.id),
            ])
            if existing:
                raise ValidationError(
                    f"{rec.student_id.name} already has an active hostel allotment."
                )

    @api.constrains('room_id')
    def _check_room_capacity(self):
        for rec in self:
            room = rec.room_id
            active = self.search_count([
                ('room_id', '=', room.id),
                ('state', '=', 'active'),
                ('id', '!=', rec.id),
            ])
            if active >= room.capacity:
                raise ValidationError(
                    f"Room {room.room_number} is full (capacity: {room.capacity})."
                )

    def action_vacate(self):
        from datetime import date
        for rec in self:
            rec.state = 'vacated'
            rec.vacate_date = date.today()


# ══════════════════════════════════════════════════════════════════
#  TRANSPORT
# ══════════════════════════════════════════════════════════════════

class TransportRoute(models.Model):
    _name = 'transport.route'
    _description = 'Bus Route'
    _rec_name = 'name'

    name = fields.Char(string="Route Name", required=True)
    route_code = fields.Char(string="Route Code")
    start_point = fields.Char(string="Start Point", required=True)
    end_point = fields.Char(string="End Point", required=True)
    stops = fields.Text(string="Stops (comma separated)")
    departure_time = fields.Float(string="Departure Time")
    arrival_time = fields.Float(string="Arrival Time")
    driver_name = fields.Char(string="Driver Name")
    driver_phone = fields.Char(string="Driver Phone")
    vehicle_no = fields.Char(string="Vehicle Number")
    capacity = fields.Integer(string="Seating Capacity", default=40)
    monthly_fee = fields.Float(string="Monthly Transport Fee")
    allotment_ids = fields.One2many('transport.allotment', 'route_id', string="Students")
    student_count = fields.Integer(
        string="Students", compute="_compute_student_count", store=True
    )

    @api.depends('allotment_ids', 'allotment_ids.state')
    def _compute_student_count(self):
        for rec in self:
            rec.student_count = len(rec.allotment_ids.filtered(lambda a: a.state == 'active'))

    @api.constrains('name')
    def _check_route_name(self):
        for rec in self:
            if not rec.name or not rec.name.strip():
                raise ValidationError("Route Name is required.")

    @api.constrains('driver_name')
    def _check_driver_name(self):
        for rec in self:
            if rec.driver_name:
                if not re.match(r"^[A-Za-z\s\.\'\-]+$", rec.driver_name.strip()):
                    raise ValidationError("Driver Name can only contain letters, spaces, dots, apostrophes, and hyphens.")

    @api.constrains('driver_phone')
    def _check_driver_phone(self):
        for rec in self:
            if rec.driver_phone:
                digits = re.sub(r'[\s\-\+\(\)]', '', rec.driver_phone)
                if not digits.isdigit():
                    raise ValidationError("Driver Phone must contain only digits.")
                if len(digits) < 10 or len(digits) > 15:
                    raise ValidationError("Driver Phone must be between 10 and 15 digits.")

    @api.constrains('vehicle_no')
    def _check_vehicle_no(self):
        for rec in self:
            if rec.vehicle_no:
                if not re.match(r'^[A-Z]{2}[\-\s]?\d{2}[\-\s]?[A-Z]{1,2}[\-\s]?\d{4}$', rec.vehicle_no.strip().upper()):
                    raise ValidationError("Vehicle Number format is invalid. Example: GJ-05-AB-1234")

    @api.constrains('capacity')
    def _check_route_capacity(self):
        for rec in self:
            if rec.capacity <= 0:
                raise ValidationError("Seating Capacity must be greater than 0.")
            if rec.capacity > 100:
                raise ValidationError("Seating Capacity cannot exceed 100.")

    @api.constrains('monthly_fee')
    def _check_monthly_fee(self):
        for rec in self:
            if rec.monthly_fee < 0:
                raise ValidationError("Monthly Transport Fee cannot be negative.")

    @api.constrains('departure_time', 'arrival_time')
    def _check_transport_times(self):
        for rec in self:
            if rec.departure_time < 0 or rec.departure_time >= 24:
                raise ValidationError("Departure Time must be between 0 and 23.99 (24-hour format).")
            if rec.arrival_time < 0 or rec.arrival_time >= 24:
                raise ValidationError("Arrival Time must be between 0 and 23.99 (24-hour format).")
            if rec.arrival_time and rec.departure_time and rec.arrival_time <= rec.departure_time:
                raise ValidationError("Arrival Time must be after Departure Time.")

    @api.model
    def action_generate_sample_routes(self):
        """
        Generate 6 demo bus routes and allot all 120 students (20 per route)
        identified by their student_id (login) field.
        Skips routes that already exist and students already allotted.
        """
        from datetime import date, timedelta

        # 6 routes × 20 students each — student_ids from Student_Info xlsx
        ROUTES = [
            {
                'name': 'City Centre – College Express',
                'route_code': 'RT-01',
                'start_point': 'City Centre Bus Stand',
                'end_point': 'College Main Gate',
                'stops': 'Railway Station, Nehru Chowk, Gandhi Road, Market Square, College Gate',
                'departure_time': 7.5,
                'arrival_time': 8.5,
                'driver_name': 'Ramesh Patel',
                'driver_phone': '9898001001',
                'vehicle_no': 'GJ-05-AB-1234',
                'capacity': 45,
                'monthly_fee': 1200.0,
                'students': [
                    # st_id,           boarding_stop
                    ('st001',  'Railway Station'),
                    ('st002',  'City Centre Bus Stand'),
                    ('st003',  'Nehru Chowk'),
                    ('st004',  'Gandhi Road'),
                    ('st005',  'Market Square'),
                    ('st006',  'Railway Station'),
                    ('st007',  'Nehru Chowk'),
                    ('st008',  'Gandhi Road'),
                    ('st009',  'Market Square'),
                    ('st010',  'City Centre Bus Stand'),
                    ('st011',  'Railway Station'),
                    ('st012',  'Nehru Chowk'),
                    ('st013',  'Gandhi Road'),
                    ('st014',  'Market Square'),
                    ('st015',  'City Centre Bus Stand'),
                    ('st016',  'Railway Station'),
                    ('st017',  'Nehru Chowk'),
                    ('st018',  'Gandhi Road'),
                    ('st019',  'Market Square'),
                    ('st020',  'City Centre Bus Stand'),
                ],
            },
            {
                'name': 'North Zone – Morning Shuttle',
                'route_code': 'RT-02',
                'start_point': 'North Bus Depot',
                'end_point': 'College Main Gate',
                'stops': 'Sector 7, Vijay Nagar, Laxmi Chowk, Patel Colony, College Gate',
                'departure_time': 7.25,
                'arrival_time': 8.25,
                'driver_name': 'Suresh Shah',
                'driver_phone': '9898001002',
                'vehicle_no': 'GJ-05-CD-5678',
                'capacity': 40,
                'monthly_fee': 1100.0,
                'students': [
                    ('STD00021', 'Sector 7'),
                    ('STD00022', 'Vijay Nagar'),
                    ('STD00023', 'Patel Colony'),
                    ('STD00024', 'Laxmi Chowk'),
                    ('STD00025', 'North Bus Depot'),
                    ('STD00026', 'Sector 7'),
                    ('STD00027', 'Vijay Nagar'),
                    ('STD00028', 'Patel Colony'),
                    ('STD00029', 'Laxmi Chowk'),
                    ('STD00030', 'North Bus Depot'),
                    ('STD00031', 'Sector 7'),
                    ('STD00032', 'Vijay Nagar'),
                    ('STD00033', 'Patel Colony'),
                    ('STD00034', 'Laxmi Chowk'),
                    ('STD00035', 'North Bus Depot'),
                    ('STD00036', 'Sector 7'),
                    ('STD00037', 'Vijay Nagar'),
                    ('STD00038', 'Patel Colony'),
                    ('STD00039', 'Laxmi Chowk'),
                    ('STD00040', 'North Bus Depot'),
                ],
            },
            {
                'name': 'South Zone – Morning Shuttle',
                'route_code': 'RT-03',
                'start_point': 'South Bus Depot',
                'end_point': 'College Main Gate',
                'stops': 'Ramnagar, Shastri Nagar, Old Market, Ring Road, College Gate',
                'departure_time': 7.0,
                'arrival_time': 8.0,
                'driver_name': 'Mahesh Trivedi',
                'driver_phone': '9898001003',
                'vehicle_no': 'GJ-05-EF-9012',
                'capacity': 50,
                'monthly_fee': 1300.0,
                'students': [
                    ('STD00041', 'Ramnagar'),
                    ('STD00042', 'Old Market'),
                    ('STD00043', 'Shastri Nagar'),
                    ('STD00044', 'Ring Road'),
                    ('STD00045', 'Ramnagar'),
                    ('STD00046', 'Old Market'),
                    ('STD00047', 'Shastri Nagar'),
                    ('STD00048', 'Ring Road'),
                    ('STD00049', 'Ramnagar'),
                    ('STD00050', 'Old Market'),
                    ('STD00051', 'Shastri Nagar'),
                    ('STD00052', 'Ring Road'),
                    ('STD00053', 'Ramnagar'),
                    ('STD00054', 'Old Market'),
                    ('STD00055', 'Shastri Nagar'),
                    ('STD00056', 'Ring Road'),
                    ('STD00057', 'Ramnagar'),
                    ('STD00058', 'Old Market'),
                    ('STD00059', 'Shastri Nagar'),
                    ('STD00060', 'Ring Road'),
                ],
            },
            {
                'name': 'East Suburb – Express',
                'route_code': 'RT-04',
                'start_point': 'East Terminus',
                'end_point': 'College Main Gate',
                'stops': 'Sunrise Colony, Tagore Nagar, Highway Cross, Bypass Road, College Gate',
                'departure_time': 7.75,
                'arrival_time': 8.75,
                'driver_name': 'Dinesh Rana',
                'driver_phone': '9898001004',
                'vehicle_no': 'GJ-05-GH-3456',
                'capacity': 40,
                'monthly_fee': 1400.0,
                'students': [
                    ('STD00061', 'Sunrise Colony'),
                    ('STD00062', 'Tagore Nagar'),
                    ('STD00063', 'Highway Cross'),
                    ('STD00064', 'Bypass Road'),
                    ('STD00065', 'Sunrise Colony'),
                    ('STD00066', 'Tagore Nagar'),
                    ('STD00067', 'Highway Cross'),
                    ('STD00068', 'Bypass Road'),
                    ('STD00069', 'Sunrise Colony'),
                    ('STD00070', 'Tagore Nagar'),
                    ('STD00071', 'Highway Cross'),
                    ('STD00072', 'Bypass Road'),
                    ('STD00073', 'Sunrise Colony'),
                    ('STD00074', 'Tagore Nagar'),
                    ('STD00075', 'Highway Cross'),
                    ('STD00076', 'Bypass Road'),
                    ('STD00077', 'Sunrise Colony'),
                    ('STD00078', 'Tagore Nagar'),
                    ('STD00079', 'Highway Cross'),
                    ('STD00080', 'Bypass Road'),
                ],
            },
            {
                'name': 'West Village – Special',
                'route_code': 'RT-05',
                'start_point': 'West Village Chowk',
                'end_point': 'College Main Gate',
                'stops': 'Ambedkar Nagar, Sardar Patel Road, Subhash Chowk, Industrial Area, College Gate',
                'departure_time': 6.75,
                'arrival_time': 8.0,
                'driver_name': 'Haresh Mistry',
                'driver_phone': '9898001005',
                'vehicle_no': 'GJ-05-IJ-7890',
                'capacity': 45,
                'monthly_fee': 1500.0,
                'students': [
                    ('STD00081', 'Ambedkar Nagar'),
                    ('STD00082', 'Sardar Patel Road'),
                    ('STD00083', 'Subhash Chowk'),
                    ('STD00084', 'Industrial Area'),
                    ('STD00085', 'West Village Chowk'),
                    ('STD00086', 'Ambedkar Nagar'),
                    ('STD00087', 'Sardar Patel Road'),
                    ('STD00088', 'Subhash Chowk'),
                    ('STD00089', 'Industrial Area'),
                    ('STD00090', 'West Village Chowk'),
                    ('STD00091', 'Ambedkar Nagar'),
                    ('STD00092', 'Sardar Patel Road'),
                    ('STD00093', 'Subhash Chowk'),
                    ('STD00094', 'Industrial Area'),
                    ('STD00095', 'West Village Chowk'),
                    ('STD00096', 'Ambedkar Nagar'),
                    ('STD00097', 'Sardar Patel Road'),
                    ('STD00098', 'Subhash Chowk'),
                    ('STD00099', 'Industrial Area'),
                    ('STD00100', 'West Village Chowk'),
                ],
            },
            {
                'name': 'Township – Late Morning',
                'route_code': 'RT-06',
                'start_point': 'New Township Gate',
                'end_point': 'College Back Gate',
                'stops': 'Township Sq, Green Park, Sindhi Colony, Science Nagar, College Back Gate',
                'departure_time': 8.0,
                'arrival_time': 9.0,
                'driver_name': 'Rajesh Desai',
                'driver_phone': '9898001006',
                'vehicle_no': 'GJ-05-KL-2345',
                'capacity': 40,
                'monthly_fee': 1000.0,
                'students': [
                    ('STD00101', 'Township Sq'),
                    ('STD00102', 'Green Park'),
                    ('STD00103', 'Sindhi Colony'),
                    ('STD00104', 'Science Nagar'),
                    ('STD00105', 'New Township Gate'),
                    ('STD00106', 'Township Sq'),
                    ('STD00107', 'Green Park'),
                    ('STD00108', 'Sindhi Colony'),
                    ('STD00109', 'Science Nagar'),
                    ('STD00110', 'New Township Gate'),
                    ('STD00111', 'Township Sq'),
                    ('STD00112', 'Green Park'),
                    ('STD00113', 'Sindhi Colony'),
                    ('STD00114', 'Science Nagar'),
                    ('STD00115', 'New Township Gate'),
                    ('STD00116', 'Township Sq'),
                    ('STD00117', 'Green Park'),
                    ('STD00118', 'Sindhi Colony'),
                    ('STD00119', 'Science Nagar'),
                    ('STD00120', 'New Township Gate'),
                ],
            },
        ]

        Allotment = self.env['transport.allotment']
        Student = self.env['student.student']
        allot_date = date.today() - timedelta(days=60)

        routes_created = 0
        allotments_created = 0
        skipped_routes = 0
        skipped_students = 0

        for route_data in ROUTES:
            students = route_data.pop('students')

            if self.search([('name', '=', route_data['name'])], limit=1):
                skipped_routes += 1
                continue

            route = self.create(route_data)
            routes_created += 1

            for st_id, bstop in students:
                student = Student.search([('student_id', '=', st_id)], limit=1)
                if not student:
                    skipped_students += 1
                    continue
                existing = Allotment.search([
                    ('student_id', '=', student.id),
                    ('state', '=', 'active'),
                ], limit=1)
                if existing:
                    skipped_students += 1
                    continue
                Allotment.create({
                    'route_id': route.id,
                    'student_id': student.id,
                    'boarding_stop': bstop,
                    'allotment_date': allot_date,
                    'state': 'active',
                })
                allotments_created += 1

        msg_parts = []
        if routes_created:
            msg_parts.append(f"{routes_created} route(s) created")
        if allotments_created:
            msg_parts.append(f"{allotments_created} student(s) allotted")
        if skipped_routes:
            msg_parts.append(f"{skipped_routes} route(s) skipped (already exist)")
        if skipped_students:
            msg_parts.append(f"{skipped_students} student(s) skipped")

        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': 'Demo Bus Routes Generated',
                'message': ', '.join(msg_parts) + '.' if msg_parts else 'Nothing to generate.',
                'type': 'success',
                'sticky': False,
            },
        }


class TransportAllotment(models.Model):
    _name = 'transport.allotment'
    _description = 'Student Transport Allotment'
    _rec_name = 'display_name'
    _order = 'allotment_date desc'

    display_name = fields.Char(
        string="Reference", compute="_compute_display_name", store=True
    )
    student_id = fields.Many2one(
        'student.student', string="Student", required=True
    )
    route_id = fields.Many2one(
        'transport.route', string="Route", required=True
    )
    boarding_stop = fields.Char(string="Boarding Stop")
    allotment_date = fields.Date(
        string="From Date", default=fields.Date.today
    )
    end_date = fields.Date(string="To Date")
    state = fields.Selection([
        ('active', 'Active'), ('inactive', 'Inactive'),
    ], string="Status", default='active')
    monthly_fee = fields.Float(
        related='route_id.monthly_fee', string="Monthly Fee", store=True
    )
    remarks = fields.Text(string="Remarks")

    @api.depends('student_id', 'route_id')
    def _compute_display_name(self):
        for rec in self:
            rec.display_name = f"{rec.student_id.name or ''} → {rec.route_id.name or ''}"

    @api.constrains('student_id')
    def _check_duplicate(self):
        for rec in self:
            existing = self.search([
                ('student_id', '=', rec.student_id.id),
                ('state', '=', 'active'),
                ('id', '!=', rec.id),
            ])
            if existing:
                raise ValidationError(
                    f"{rec.student_id.name} is already allotted to an active transport route."
                )

    def action_deactivate(self):
        from datetime import date
        for rec in self:
            rec.state = 'inactive'
            rec.end_date = date.today()