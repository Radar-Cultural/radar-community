"""Admin datetime widgets that round-trip stored microseconds."""

from django.contrib.admin.widgets import AdminSplitDateTime, BaseAdminTimeWidget


class PreciseAdminTimeWidget(BaseAdminTimeWidget):
    supports_microseconds = True

    def __init__(self, attrs=None):
        super().__init__(attrs={'size': '15', **(attrs or {})}, format='%H:%M:%S.%f')


class PreciseAdminSplitDateTime(AdminSplitDateTime):
    supports_microseconds = True

    def __init__(self, attrs=None):
        super().__init__(attrs)
        self.widgets[1] = PreciseAdminTimeWidget()
