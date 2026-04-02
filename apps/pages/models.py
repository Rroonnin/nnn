from django.db import models
from django.utils import timezone

# Create your models here.

class Product(models.Model):
    id    = models.AutoField(primary_key=True)
    name  = models.CharField(max_length = 100) 
    info  = models.CharField(max_length = 100, default = '')
    price = models.IntegerField(blank=True, null=True)

    def __str__(self):
        return self.name

class InternetPoint(models.Model):
    name = models.CharField(max_length=100)
    latitude = models.FloatField()
    longitude = models.FloatField()
    provider = models.CharField(max_length=100, blank=True)
    description = models.TextField(blank=True)
    
    POINT_TYPES = (
        ('olt', 'OLT'),
        ('odc', 'ODC'),
        ('odp', 'ODP'),
        ('ont', 'ONT / Pelanggan FO'),
        ('starlink', 'Starlink'),
        ('noc-server', 'NOC & Server'),
        ('public-wifi', 'WiFi Public'),
        ('wifi-access', 'WiFi Akses'),
        ('wifi-link', 'Link WiFi'),
        ('shelter', 'Shelter / Cabinet'),
    )
    point_type = models.CharField(max_length=30, choices=POINT_TYPES, default='ont')

    # --- Monitoring Method ---
    MONITORING_METHOD = (
        ('tr069', 'TR-069 (GenieACS)'),
        ('ping', 'ICMP Ping'),
        ('snmp', 'SNMP'),
        ('none', 'Tidak Dimonitor'),
    )
    monitoring_method = models.CharField(
        max_length=10,
        choices=MONITORING_METHOD,
        default='none',
        verbose_name='Metode Monitoring'
    )

    # --- Identitas Device ---
    # Untuk TR-069: diisi dengan _id dari GenieACS (format: OUI-ProductClass-SerialNumber)
    genieacs_device_id = models.CharField(
        max_length=200,
        blank=True,
        verbose_name='GenieACS Device ID',
        help_text='Format: OUI-ProductClass-SerialNumber, contoh: 48F8FF-FTTH-48F8FF1FD0B5'
    )
    # Untuk ping/SNMP: IP device di jaringan lokal
    device_ip = models.GenericIPAddressField(
        null=True,
        blank=True,
        verbose_name='IP Device',
        help_text='IP device untuk metode ping atau SNMP'
    )

    # --- Status Monitoring ---
    STATUS_CHOICES = (
        ('online', 'Online'),
        ('offline', 'Offline'),
        ('unknown', 'Tidak Diketahui'),
    )
    status = models.CharField(
        max_length=10,
        choices=STATUS_CHOICES,
        default='unknown',
        verbose_name='Status'
    )
    last_seen = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name='Terakhir Online',
        help_text='Waktu terakhir device terdeteksi online (dari _lastInform GenieACS)'
    )
    last_checked = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name='Terakhir Dicek',
        help_text='Waktu terakhir sistem melakukan pengecekan status'
    )

    # --- Data Teknis dari GenieACS ---
    uptime = models.PositiveIntegerField(
        null=True,
        blank=True,
        verbose_name='Uptime (detik)',
        help_text='Uptime device dalam detik dari DeviceInfo.UpTime'
    )
    software_version = models.CharField(
        max_length=100,
        blank=True,
        verbose_name='Versi Firmware'
    )
    wan_ip = models.GenericIPAddressField(
        null=True,
        blank=True,
        verbose_name='WAN IP',
        help_text='IP WAN device jika tersedia'
    )
    rx_power = models.FloatField(
        null=True,
        blank=True,
        verbose_name='RX Power (dBm)',
        help_text='Sinyal optik yang diterima ONT, dalam dBm'
    )
    ssid = models.CharField(
        max_length=100,
        blank=True,
        verbose_name='SSID WiFi',
        help_text='SSID WiFi aktif yang dikonfigurasi di device'
    )

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name
    
    @property
    def uptime_human(self):
        """Konversi uptime detik ke format hari/jam/menit yang mudah dibaca."""
        if self.uptime is None:
            return '-'
        days = self.uptime // 86400
        hours = (self.uptime % 86400) // 3600
        minutes = (self.uptime % 3600) // 60
        if days > 0:
            return f"{days}h {hours}j {minutes}m"
        elif hours > 0:
            return f"{hours}j {minutes}m"
        return f"{minutes}m"

    @property
    def is_online(self):
        return self.status == 'online'
    
    @property
    def get_oui_and_product_class(self):
        from urllib.parse import unquote
        device_id = unquote(self.genieacs_device_id)
        parts = device_id.split('-')
        if len(parts) < 3:
            return '', ''
        oui = parts[0]
        serial = parts[-1]
        product_class = '-'.join(parts[1:-1])
        return oui, product_class
    
    class Meta:
        verbose_name = 'Titik Internet'
        verbose_name_plural = 'Titik Internet'
    
class FiberConnection(models.Model):
    STATUS_CHOICES = (
        ('active', 'Aktif'),
        ('planned', 'Planned'),
        ('down', 'Down'),
    )

    name = models.CharField(max_length=100)
    point_from = models.ForeignKey(
        InternetPoint, 
        on_delete=models.CASCADE, 
        related_name='connections_from',
        verbose_name='Titik Asal'
    )
    point_to = models.ForeignKey(
        InternetPoint, 
        on_delete=models.CASCADE, 
        related_name='connections_to',
        verbose_name='Titik Tujuan'
    )
    route = models.JSONField(
        default=list,
        blank=True,
        help_text='Jalur: [[lat,lng], [lat,lng], ...] — diisi otomatis via peta'
    )

    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='active')
    # Tambahan: apakah status ini di-manage otomatis dari status device, atau manual
    auto_status = models.BooleanField(
        default=True,
        verbose_name='Status Otomatis',
        help_text='Jika aktif, status fiber mengikuti status device di kedua ujung secara otomatis'
    )
    last_status_change = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name='Terakhir Status Berubah',
        help_text='Waktu terakhir status fiber berubah'
    )

    vendor = models.CharField(max_length=100, blank=True, verbose_name='Vendor/Kontraktor')
    description = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.name} ({self.point_from} → {self.point_to})"
    
    def update_status_from_points(self):
        """
        Update status fiber berdasarkan status device di kedua ujung.
        Logika: jika salah satu ujung offline → fiber down.
        Hanya jalan jika auto_status = True.
        """
        if not self.auto_status:
            return

        point_from_offline = self.point_from.status == 'offline'
        point_to_offline = self.point_to.status == 'offline'

        new_status = 'down' if (point_from_offline or point_to_offline) else 'active'

        if new_status != self.status:
            self.status = new_status
            self.last_status_change = timezone.now()
            self.save(update_fields=['status', 'last_status_change'])

    class Meta:
        verbose_name = 'Koneksi Fiber Optik'
        verbose_name_plural = 'Koneksi Fiber Optik'

class DeviceParameterProfile(models.Model):
    """
    Menyimpan mapping path parameter TR-069 per OUI + ProductClass.
    Admin mengisi ini secara manual setelah identifikasi device baru.
    Satu profile berlaku untuk semua device dengan OUI + ProductClass yang sama.
    """

    # --- Identitas ---
    oui = models.CharField(
        max_length=20,
        verbose_name='OUI',
        help_text='6 karakter pertama dari device_id GenieACS, contoh: 48F8FF'
    )
    product_class = models.CharField(
        max_length=100,
        verbose_name='Product Class',
        help_text='Bagian tengah dari device_id GenieACS, contoh: FTTH'
    )
    vendor_name = models.CharField(
        max_length=100,
        blank=True,
        verbose_name='Nama Vendor',
        help_text='Opsional, untuk referensi admin. Contoh: ZTE, Huawei, FiberHome'
    )
    notes = models.TextField(
        blank=True,
        verbose_name='Catatan',
        help_text='Catatan tambahan tentang device ini'
    )

    # --- Path Parameter WiFi ---
    ssid_path = models.CharField(
        max_length=300,
        blank=True,
        verbose_name='Path SSID',
        help_text='Contoh: InternetGatewayDevice.LANDevice.1.WLANConfiguration.1.SSID'
    )
    password_path = models.CharField(
        max_length=300,
        blank=True,
        verbose_name='Path Password',
        help_text='Contoh: InternetGatewayDevice.LANDevice.1.WLANConfiguration.1.PreSharedKey.1.KeyPassphrase'
    )

    # --- Path Parameter Sinyal Optik ---
    rx_power_path = models.CharField(
        max_length=300,
        blank=True,
        verbose_name='Path RX Power',
        help_text='Contoh: InternetGatewayDevice.WANDevice.1.X_CT-COM_EponInterfaceConfig.RXPower'
    )

    # --- Path Parameter WAN IP ---
    wan_ip_path = models.CharField(
        max_length=300,
        blank=True,
        verbose_name='Path WAN IP',
        help_text='Contoh: InternetGatewayDevice.WANDevice.1.WANConnectionDevice.1.WANPPPConnection.1.ExternalIPAddress'
    )

    # --- Raw Parameter (hasil query saat provision) ---
    raw_parameters = models.JSONField(
        default=dict,
        blank=True,
        verbose_name='Raw Parameters',
        help_text='Seluruh parameter device hasil query GenieACS saat provision. Digunakan admin untuk identifikasi path.'
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.oui}-{self.product_class} ({self.vendor_name or 'Unknown'})"

    @property
    def has_wifi_profile(self):
        """Return True jika path SSID dan password sudah diisi."""
        return bool(self.ssid_path and self.password_path)

    @property
    def is_complete(self):
        """Return True jika semua path utama sudah diisi."""
        return bool(self.ssid_path and self.password_path and self.rx_power_path)

    class Meta:
        verbose_name = 'Device Parameter Profile'
        verbose_name_plural = 'Device Parameter Profiles'
        unique_together = ('oui', 'product_class')
        ordering = ['oui', 'product_class']