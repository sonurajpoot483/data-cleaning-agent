"""Exception hierarchy. Every expected failure derives from CleaningAgentError."""


class CleaningAgentError(Exception):
    """Base class for all expected cleaning-agent failures."""


class ConfigError(CleaningAgentError):
    """The configuration file is missing, unparsable or invalid."""


class DataLoadError(CleaningAgentError):
    """A dataset could not be found, read or written."""


class SchemaError(CleaningAgentError):
    """The dataset does not have the required columns."""


class DataValidationError(CleaningAgentError):
    """Cleaned data still violates the configured column rules (strict mode)."""


class RawDataProtectionError(CleaningAgentError):
    """An operation would write to, or has modified, a protected raw dataset."""
