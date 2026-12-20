"""Hindi (Devanagari) call script copy templates (pending native-speaker review, H-8)."""

from __future__ import annotations

from hoarfrost.domain.models import CropClass

DEFAULT_NAME_HI = "किसान जी"
TIME_WINDOW_HI = "रात 10 से सुबह 7"
RECHECK_10PM_HI = "अनिश्चितता है, रात 10 बजे फिर जाँचें।"

CROP_LABELS_HI: dict[CropClass, str] = {
    CropClass.SENSITIVE: "नाज़ुक फसल",
    CropClass.MODERATE: "मध्यम फसल",
    CropClass.HARDY: "सख़्त फसल",
}

GENERAL_CROP_HI = "फसल"

CALL_HIGH_HI = "{name}, {window} के बीच {crop} के लिए पाले का खतरा है, ज़मीन लगभग {temp}।"
CALL_WATCH_HI = "{name}, {window} के बीच {crop} के लिए सतर्कता है, ज़मीन लगभग {temp}।"
CALL_LOW_COOL_HI = "{name}, {window} के बीच {crop} पर पाले का खतरा कम है, ज़मीन लगभग {temp}।"
CALL_WARM_HI = "{name}, आज रात ठंड या पाले का कोई खतरा नहीं है।"
CALL_INSUFFICIENT_HI = "{name}, आज रात मौसम डेटा पर्याप्त नहीं है, इसलिए पाले की सलाह नहीं दी जा रही।"
