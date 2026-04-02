document.addEventListener('DOMContentLoaded', function () {

    const latInput = document.getElementById('id_latitude');
    const lngInput = document.getElementById('id_longitude');

    if (!latInput || !lngInput) return;

    // container map
    const mapDiv = document.createElement('div');
    mapDiv.style.height = '400px';
    mapDiv.style.marginBottom = '10px';

    latInput.parentNode.insertBefore(mapDiv, latInput);

    const lat = parseFloat(latInput.value) || 1.678814;
    const lng = parseFloat(lngInput.value) || 101.460382;

    const map = L.map(mapDiv).setView([lat, lng], 13);

    L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
        attribution: '© Diskominfotiksan Dumai'
    }).addTo(map);

    const marker = L.marker([lat, lng], { draggable: true }).addTo(map);

    marker.on('dragend', function (e) {
        const p = e.target.getLatLng();
        latInput.value = p.lat.toFixed(6);
        lngInput.value = p.lng.toFixed(6);
    });

    map.on('click', function (e) {
        marker.setLatLng(e.latlng);
        latInput.value = e.latlng.lat.toFixed(6);
        lngInput.value = e.latlng.lng.toFixed(6);
    });
});
