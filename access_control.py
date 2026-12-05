"""Fail-closed access diagnostics. No retries, alternate routes or challenge bypass."""
class AccessBlocked(RuntimeError):
    def __init__(self,reason,status,diagnostic):
        self.status=status
        self.reason=reason
        self.diagnostic=diagnostic
        super().__init__(f'Erişim kontrolü: {reason}; tarama durduruldu. Teşhis: {diagnostic}')
