from abc import ABC, abstractmethod
from fastapi import Request

class AuthenticationProvider(ABC):
    @abstractmethod
    def get_user(self, request: Request) -> str:
        pass

class NoOpAuthentication(AuthenticationProvider):
    def get_user(self, request: Request) -> str:
        return "anonymous"
