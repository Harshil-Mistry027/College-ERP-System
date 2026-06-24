/** @odoo-module **/

import { registry } from "@web/core/registry";
import { Component, onMounted } from "@odoo/owl";
import { rpc } from "@web/core/network/rpc";

class QRScanner extends Component {

    setup() {
        onMounted(() => {
            this.startCamera();
        });
    }

    async startCamera() {
        const video = document.getElementById("qr-video");
        const canvas = document.getElementById("qr-canvas");
        const ctx = canvas.getContext("2d");

        const stream = await navigator.mediaDevices.getUserMedia({
            video: { facingMode: "environment" }
        });

        video.srcObject = stream;
        video.play();

        video.addEventListener("loadeddata", () => {
            this.scanFrame(video, canvas, ctx);
        });
    }

    async scanFrame(video, canvas, ctx) {
        canvas.width = video.videoWidth;
        canvas.height = video.videoHeight;

        ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
        const imageData = ctx.getImageData(0, 0, canvas.width, canvas.height);

        const code = jsQR(imageData.data, canvas.width, canvas.height);

        if (code) {
            console.log("QR READ VALUE:", code.data);
            try {
                let scannedValue = code.data;

                // If QR contains full URL, extract only last part
                if (scannedValue.includes("/")) {
                    scannedValue = scannedValue.split("/").pop();
                }

                const timetableId = this.props.action.params?.timetable_id;

                const result = await rpc("/attendance/scan_qr", {
                    qr_token: scannedValue,
                    timetable_id: timetableId,
                });

                document.getElementById("scan-status").innerText = result.message;

                if (result.status === "success") {

                    video.srcObject.getTracks().forEach(track => track.stop());

                    // Redirect to attendance table form view
                    window.location.href =
                        `/web#id=${result.attendance_id}&model=student.attendance.table&view_type=form`;
                }

            } catch (error) {
                document.getElementById("scan-status").innerText = "Server Error";
            }

        } else {
            requestAnimationFrame(() =>
                this.scanFrame(video, canvas, ctx)
            );
        }
    }
}

QRScanner.template = "student_management.QRScannerTemplate";

registry.category("actions").add("qr_scanner_action", QRScanner);