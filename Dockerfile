# Use the official Odoo 18 Community base image
FROM odoo:18.0

# Switch to root to configure custom module pathways
USER root

# Copy your local module files directly into Odoo's custom addons path
COPY . /usr/lib/python3/dist-packages/odoo/addons/student_management/

# Expose Odoo's web execution engine port
EXPOSE 8069

# Revert back to the secure default odoo user context
USER odoo