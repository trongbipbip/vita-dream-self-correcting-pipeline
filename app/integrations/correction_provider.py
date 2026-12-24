from abc import ABC,abstractmethod
class CorrectionProvider(ABC):
    @abstractmethod
    def create_handoff(self,**context)->str: ...
class DreamMCPProvider(CorrectionProvider):
    def create_handoff(self,**context)->str:
        raise NotImplementedError('Direct Dream MCP provider is inactive until an approved OAuth client and supported integration are available.')
