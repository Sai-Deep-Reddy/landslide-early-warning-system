"""CAP dissemination is unavailable in the research build.

No XML is generated: scientific validation, authenticated approval, official
sender configuration and CAP schema validation are not established. A caller-
supplied officer name or status can never unlock this boundary.
"""

class OperationalWarningDisabled(PermissionError):
    pass


def build_alert(*args, **kwargs):
    raise OperationalWarningDisabled("CAP export disabled: research-only system; no official warnings.")


def approve(*args, **kwargs):
    raise OperationalWarningDisabled("Approval disabled: scientific validation and authenticated authority required.")


def validate(xml_str):
    return False, ["CAP validation/export unavailable; no official XSD validation implemented."]
