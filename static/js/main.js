document.addEventListener('DOMContentLoaded', () => {
    // 0. Bugatti-Style Ambient Backdrop Slideshow & Cursor Spotlight
    const slides = document.querySelectorAll('.backdrop-slide');
    if (slides.length > 1) {
        let currentSlide = 0;
        setInterval(() => {
            slides[currentSlide].classList.remove('active');
            currentSlide = (currentSlide + 1) % slides.length;
            slides[currentSlide].classList.add('active');
        }, 7000);
    }

    const cursorGlow = document.getElementById('cursorGlow');
    if (cursorGlow) {
        let mouseX = -500, mouseY = -500;
        let currentX = -500, currentY = -500;

        window.addEventListener('mousemove', (e) => {
            mouseX = e.clientX;
            mouseY = e.clientY;
        }, { passive: true });

        function animateGlow() {
            // Smooth, lag-free GPU interpolation (increase 0.28 toward 1.0 for instant 1:1 tracking)
            currentX += (mouseX - currentX) * 0.28;
            currentY += (mouseY - currentY) * 0.28;
            cursorGlow.style.transform = `translate3d(${currentX - 160}px, ${currentY - 160}px, 0)`;
            requestAnimationFrame(animateGlow);
        }
        requestAnimationFrame(animateGlow);
    }

    // 1. Live Room Search / Filter on Rooms Page (Lab 2)
    const searchInput = document.getElementById('roomSearchInput');
    const roomsTable = document.getElementById('roomsTable');
    if (searchInput && roomsTable) {
        searchInput.addEventListener('keyup', () => {
            const filter = searchInput.value.toLowerCase();
            const rows = roomsTable.querySelectorAll('tbody tr');
            rows.forEach(row => {
                const text = row.textContent.toLowerCase();
                row.style.display = text.includes(filter) ? '' : 'none';
            });
        });
    }

    // 2. Toggle Booking Drawer Visibility (Lab 2)
    const toggleBtn = document.getElementById('toggleBookingFormBtn');
    const drawer = document.getElementById('newBookingDrawer');
    if (toggleBtn && drawer) {
        toggleBtn.addEventListener('click', () => {
            const isHidden = drawer.style.display === 'none';
            drawer.style.display = isHidden ? 'block' : 'none';
            toggleBtn.textContent = isHidden ? '- Hide Reservation Form' : '+ New Room Reservation';
        });
    }

    // 3. Working AJAX / Fetch API Quote Calculator (Final Project Requirement)
    const calcBtn = document.getElementById('calculateBtn');
    if (calcBtn) {
        calcBtn.addEventListener('click', async () => {
            const roomId = document.getElementById('calcRoom').value;
            const checkIn = document.getElementById('calcCheckIn').value;
            const checkOut = document.getElementById('calcCheckOut').value;
            const resultBox = document.getElementById('quoteResult');

            if (!checkIn || !checkOut) {
                alert('Please select both Check-In and Check-Out dates.');
                return;
            }

            try {
                const response = await fetch(`/api/calculate-quote/?room_id=${encodeURIComponent(roomId)}&check_in=${encodeURIComponent(checkIn)}&check_out=${encodeURIComponent(checkOut)}`);
                const data = await response.json();
                resultBox.style.display = 'block';

                if (response.ok && !data.error) {
                    resultBox.innerHTML = `
                        <h4>Estimated Stay Quote (${data.currency})</h4>
                        <p><strong>Suite ${data.room_number}</strong> (${data.room_type})</p>
                        <p>Duration: <strong>${data.nights} Night(s)</strong> @ ${data.rate_formatted}/night</p>
                        <p>Estimated Room Total: <strong>${data.total_formatted}</strong></p>
                    `;
                } else {
                    resultBox.innerHTML = `<p style="color:#E5A99C;"><strong>Error:</strong> ${data.error || 'Unable to calculate quote.'}</p>`;
                }
            } catch (err) {
                console.error('Quote fetch error:', err);
                resultBox.style.display = 'block';
                resultBox.innerHTML = `<p style="color:#E5A99C;"><strong>Error:</strong> Could not reach the quote calculator service.</p>`;
            }
        });
    }

    // 4. Client-Side Date Validation on Booking Form (Lab 2)
    const bookingForm = document.getElementById('bookingCreateForm');
    if (bookingForm) {
        bookingForm.addEventListener('submit', (e) => {
            const checkInField = bookingForm.querySelector('input[name="check_in"]');
            const checkOutField = bookingForm.querySelector('input[name="check_out"]');
            if (checkInField && checkOutField && checkInField.value && checkOutField.value) {
                if (new Date(checkOutField.value) <= new Date(checkInField.value)) {
                    e.preventDefault();
                    alert('Validation Error: Check-out date must be after Check-in date!');
                }
            }
        });
    }
});

// 5. Confirmation Prompt for Destructive Delete Actions (Lab 2)
function confirmDelete(bookingCode) {
    return confirm(`Are you sure you want to cancel and delete reservation ${bookingCode}?`);
}
