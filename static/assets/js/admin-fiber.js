(function () {
    let map, routeLayer, markerFrom, markerTo, waypointMarkers = [];
    let routeCoords = [];

    const colorMap = {
        "fo": "#2E86DE",
        "starlink": "#6F42C1",
        "noc-server": "#E74C3C",
        "public-wifi": "#27AE60",
        "wifi-access": "#F1C40F",
        "wifi-link": "#E67E22",
    };

    function initMap() {
        const mapDiv = document.getElementById('fiber-map');
        if (!mapDiv) return;

        map = L.map('fiber-map').setView([1.678814, 101.460382], 13);

        L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
            attribution: '© Diskominfotiksan Dumai'
        }).addTo(map);

        routeLayer = L.polyline([], {
            color: '#FF6600',
            weight: 4,
            opacity: 0.8,
            dashArray: '10,5'
        }).addTo(map);

        // Tambah info panel
        const info = L.control({ position: 'topright' });
        info.onAdd = function () {
            const div = L.DomUtil.create('div');
            div.innerHTML = `
                <div style="background:white;padding:10px;border-radius:8px;box-shadow:0 2px 6px rgba(0,0,0,0.3);font-size:13px;min-width:200px;">
                    <b>🗺️ Panduan</b><br>
                    <span style="color:#555">
                        1. Pilih Titik Asal & Tujuan di atas<br>
                        2. Klik peta untuk tambah waypoint jalur<br>
                        3. Klik marker waypoint untuk hapus
                    </span><br><br>
                    <button type="button" id="btn-clear-route" style="background:#E74C3C;color:white;border:none;padding:5px 10px;border-radius:4px;cursor:pointer;width:100%">
                        🗑️ Hapus Semua Waypoint
                    </button>
                </div>
            `;
            return div;
        };
        info.addTo(map);

        // Klik peta = tambah waypoint
        map.on('click', function (e) {
            addWaypoint(e.latlng);
        });

        // Load existing route kalau edit
        const routeInput = document.getElementById('id_route');
        if (routeInput && routeInput.value && routeInput.value !== '[]') {
            try {
                const existing = JSON.parse(routeInput.value);
                if (existing.length > 0) {
                    existing.forEach(coord => addWaypoint({ lat: coord[0], lng: coord[1] }, false));
                }
            } catch (e) {}
        }

        // Tombol hapus semua waypoint
        setTimeout(() => {
            const btnClear = document.getElementById('btn-clear-route');
            if (btnClear) {
                btnClear.addEventListener('click', function (e) {
                    L.DomEvent.stopPropagation(e);
                    clearWaypoints();
                });
            }
        }, 500);

        // Watch perubahan point_from & point_to
        watchPointSelects();
    }

    function addWaypoint(latlng, updateInput = true) {
        const marker = L.circleMarker(latlng, {
            radius: 6,
            color: '#FF6600',
            fillColor: '#FF6600',
            fillOpacity: 0.9,
            weight: 2
        }).addTo(map);

        marker.on('click', function (e) {
            L.DomEvent.stopPropagation(e);
            map.removeLayer(marker);
            waypointMarkers = waypointMarkers.filter(m => m !== marker);
            routeCoords = routeCoords.filter(c => !(c[0] === latlng.lat && c[1] === latlng.lng));
            updateRoute();
        });

        waypointMarkers.push(marker);
        routeCoords.push([latlng.lat, latlng.lng]);

        if (updateInput) updateRoute();
    }

    function clearWaypoints() {
        waypointMarkers.forEach(m => map.removeLayer(m));
        waypointMarkers = [];
        routeCoords = [];
        updateRoute();
    }

    function updateRoute() {
        // Gabungkan: titik from + waypoints + titik to
        let allCoords = [];

        if (markerFrom) allCoords.push([markerFrom.getLatLng().lat, markerFrom.getLatLng().lng]);
        allCoords = allCoords.concat(routeCoords);
        if (markerTo) allCoords.push([markerTo.getLatLng().lat, markerTo.getLatLng().lng]);

        routeLayer.setLatLngs(allCoords);

        // Simpan ke hidden input (hanya waypoints, bukan titik from/to)
        const routeInput = document.getElementById('id_route');
        if (routeInput) {
            routeInput.value = JSON.stringify(routeCoords);
        }
    }

    function watchPointSelects() {
        const selectFrom = document.getElementById('id_point_from');
        const selectTo = document.getElementById('id_point_to');

        if (selectFrom) selectFrom.addEventListener('change', () => loadPointMarker('from', selectFrom.value));
        if (selectTo) selectTo.addEventListener('change', () => loadPointMarker('to', selectTo.value));

        // Load awal kalau sudah ada nilai (mode edit)
        if (selectFrom?.value) loadPointMarker('from', selectFrom.value);
        if (selectTo?.value) loadPointMarker('to', selectTo.value);
    }

    function loadPointMarker(type, pointId) {
        if (!pointId) return;

        fetch(`/pages/api/internet-point/${pointId}/`)
            .then(res => res.json())
            .then(data => {
                const latlng = [data.latitude, data.longitude];
                const color = colorMap[data.point_type] || '#3388ff';

                if (type === 'from') {
                    if (markerFrom) map.removeLayer(markerFrom);
                    markerFrom = L.circleMarker(latlng, {
                        radius: 8,
                        color: color,
                        fillColor: color,
                        fillOpacity: 1,
                        weight: 3
                    }).addTo(map).bindTooltip(`📍 Asal: ${data.name}`, { permanent: true, direction: 'top' });
                } else {
                    if (markerTo) map.removeLayer(markerTo);
                    markerTo = L.circleMarker(latlng, {
                        radius: 8,
                        color: color,
                        fillColor: color,
                        fillOpacity: 1,
                        weight: 3
                    }).addTo(map).bindTooltip(`🏁 Tujuan: ${data.name}`, { permanent: true, direction: 'top' });
                }

                // Fit map ke kedua titik kalau keduanya sudah ada
                if (markerFrom && markerTo) {
                    map.fitBounds([
                        markerFrom.getLatLng(),
                        markerTo.getLatLng()
                    ], { padding: [50, 50] });
                } else {
                    map.setView(latlng, 15);
                }

                updateRoute();
            });
    }

    // Tunggu DOM siap
    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', initMap);
    } else {
        initMap();
    }
})();