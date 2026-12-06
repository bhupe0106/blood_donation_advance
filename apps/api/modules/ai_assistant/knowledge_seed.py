"""Reviewed educational articles (English + Tamil).

These are demonstration knowledge-base entries with citations to public
guidance. Production deployment requires named clinical review and versioning
(see docs/product/clinical-checklist.md). The assistant never uses them to
decide eligibility.
"""

ARTICLES = [
    {
        "slug": "donor-registration",
        "language": "en",
        "category": "platform",
        "title": "Registering as a blood donor on LifeLink AI",
        "summary": "Create a profile, verify contact details, and grant matching consent.",
        "content": (
            "Create an account, verify your email, then complete your donor profile with your self-reported blood group, "
            "date of birth and approximate location. Grant matching consent and keep availability on so verified facilities "
            "can invite you. You control your preferred radius and can withdraw consent at any time in Privacy settings. "
            "LifeLink AI never shares your exact location. Donation eligibility is always confirmed by the facility."
        ),
        "source_title": "LifeLink AI product guide",
        "source_url": "/about",
        "reviewed": True,
    },
    {
        "slug": "donor-registration",
        "language": "ta",
        "category": "platform",
        "title": "LifeLink AI-ல் இரத்த தானியாக பதிவு செய்வது",
        "summary": "சுயவிவரம் உருவாக்கி, தொடர்பை சரிபார்த்து, ஒப்புதல் அளிக்கவும்.",
        "content": (
            "கணக்கை உருவாக்கி, மின்னஞ்சலை சரிபார்த்து, இரத்த வகை, பிறந்த தேதி மற்றும் தோராயமான இருப்பிடத்தை பூர்த்தி செய்யவும். "
            "பொருந்தும் ஒப்புதலை வழங்கி, கிடைக்கும் நிலையை இயக்கத்தில் வைத்தால் சரிபார்க்கப்பட்ட மருத்துவமனைகள் உங்களை அழைக்கலாம். "
            "உங்கள் துல்லியமான இருப்பிடம் யாருக்கும் காட்டப்படாது. தானத்திற்கான தகுதியை மருத்துவமனையே உறுதி செய்யும்."
        ),
        "source_title": "LifeLink AI தயாரிப்பு வழிகாட்டி",
        "source_url": "/about",
        "reviewed": True,
    },
    {
        "slug": "before-donation",
        "language": "en",
        "category": "preparation",
        "title": "Preparing for a blood donation",
        "summary": "Eat well, hydrate, sleep, and bring photo identification.",
        "content": (
            "Eat a normal iron-rich meal within a few hours of donating and drink water beforehand. Avoid alcohol and strenuous "
            "exercise before donating, and aim for a good night's sleep. Bring a government photo ID and a list of medicines you take. "
            "The facility will check your haemoglobin and health history on the day; only their clinical team can confirm eligibility."
        ),
        "source_title": "NHS Blood and Transplant — preparing to donate",
        "source_url": "https://www.blood.co.uk/the-donation-process/",
        "reviewed": True,
    },
    {
        "slug": "before-donation",
        "language": "ta",
        "category": "preparation",
        "title": "இரத்த தானத்திற்கு தயாராகுவது",
        "summary": "சாப்பிடுங்கள், தண்ணீர் குடியுங்கள், நல்ல தூக்கம், அடையாள ஆவணம் எடுத்து வாருங்கள்.",
        "content": (
            "தானம் செய்வதற்கு சில மணி நேரம் முன் சாதாரண இரும்புச்சத்து உணவை சாப்பிடுங்கள், தண்ணீர் குடியுங்கள். "
            "மது மற்றும் கடினமான உடற்பயிற்சியை தவிர்க்கவும். அரசு புகைப்பட அடையாள அட்டை மற்றும் நீங்கள் எடுக்கும் மருந்துகளின் பட்டியலை எடுத்து வாருங்கள். "
            "அன்றைய நாளில் மருத்துவமனை ஹீமோகுளோபின் மற்றும் உடல்நிலை வரலாற்றை சரிபார்க்கும்; தகுதியை அவர்களின் மருத்துவ குழுவே உறுதி செய்யும்."
        ),
        "source_title": "NHS Blood and Transplant",
        "source_url": "https://www.blood.co.uk/the-donation-process/",
        "reviewed": True,
    },
    {
        "slug": "donation-process",
        "language": "en",
        "category": "process",
        "title": "What happens during donation",
        "summary": "Registration, health check, donation, refreshments, and rest.",
        "content": (
            "A typical whole-blood donation takes about 30–45 minutes including registration and recovery. A trained professional "
            "checks your identity and health history, takes a small finger-prick sample, and then collects roughly 450 ml using sterile, "
            "single-use equipment. You can ask questions at any point and stop if you feel unwell. After donating, rest and take refreshments."
        ),
        "source_title": "WHO — Blood safety and availability",
        "source_url": "https://www.who.int/news-room/fact-sheets/detail/blood-safety-and-availability",
        "reviewed": True,
    },
    {
        "slug": "after-donation",
        "language": "en",
        "category": "aftercare",
        "title": "After your donation",
        "summary": "Hydrate, avoid heavy lifting, and follow facility advice.",
        "content": (
            "Keep the dressing on for the period the facility advises, drink plenty of fluids, and avoid heavy lifting or intense exercise "
            "for the rest of the day. If you feel dizzy, sit or lie down and raise your legs. Contact the donation facility or a clinician if "
            "bleeding, fainting or unusual symptoms occur. Your next donation interval is confirmed by the facility."
        ),
        "source_title": "NHS Blood and Transplant — after donating",
        "source_url": "https://www.blood.co.uk/the-donation-process/after-your-donation/",
        "reviewed": True,
    },
    {
        "slug": "after-donation",
        "language": "ta",
        "category": "aftercare",
        "title": "தானத்திற்குப் பிறகு",
        "summary": "தண்ணீர் குடியுங்கள், கனமான வேலை தவிர்க்கவும், மருத்துவமனை அறிவுரையை பின்பற்றவும்.",
        "content": (
            "மருத்துவமனை கூறும் நேரம் வரை கட்டு போட்ட இடத்தை பாதுகாக்கவும், நிறைய தண்ணீர் குடிக்கவும், அன்றைய தினம் கனமான பொருட்களை தூக்குவதையும் "
            "கடினமான உடற்பயிற்சியையும் தவிர்க்கவும். தலைச்சுற்றல் ஏற்பட்டால் உட்கார்ந்து அல்லது படுத்து கால்களை உயர்த்தவும். "
            "இரத்தப்போக்கு அல்லது அசாதாரண அறிகுறிகள் இருந்தால் மருத்துவமனையை அல்லது மருத்துவரை அணுகவும்."
        ),
        "source_title": "NHS Blood and Transplant",
        "source_url": "https://www.blood.co.uk/the-donation-process/after-your-donation/",
        "reviewed": True,
    },
    {
        "slug": "request-verification",
        "language": "en",
        "category": "platform",
        "title": "How blood requests are verified",
        "summary": "Facility staff verify requests before donors are contacted.",
        "content": (
            "A requester selects a verified hospital or blood bank, an opaque hospital reference, the blood component and the number of units. "
            "The request is visible to that facility's staff, who verify or reject it. Only verified requests can trigger donor invitations. "
            "Unverified requests never produce emergency broadcasts. Donors can accept or decline, then book an appointment at the facility."
        ),
        "source_title": "LifeLink AI product guide",
        "source_url": "/about",
        "reviewed": True,
    },
    {
        "slug": "consent-privacy",
        "language": "en",
        "category": "privacy",
        "title": "Your consent and privacy controls",
        "summary": "Control matching, contact sharing, exports and deletion requests.",
        "content": (
            "Matching consent is optional and can be withdrawn at any time, which immediately removes you from new matching runs. Contact sharing "
            "is a separate consent; without it facilities see only a masked phone number. You can export your data and request deletion in Privacy settings. "
            "Audit records and legally required clinical records may be retained under the documented retention policy."
        ),
        "source_title": "LifeLink AI privacy design",
        "source_url": "/privacy",
        "reviewed": True,
    },
    {
        "slug": "consent-privacy",
        "language": "ta",
        "category": "privacy",
        "title": "ஒப்புதல் மற்றும் தனியுரிமை",
        "summary": "பொருத்தம், தொடர்பு பகிர்வு, தரவு ஏற்றுமதி மற்றும் நீக்க கோரிக்கைகளை நீங்கள் கட்டுப்படுத்தலாம்.",
        "content": (
            "பொருந்தும் ஒப்புதல் விருப்பமானது; எப்போது வேண்டுமானாலும் திரும்பப் பெறலாம். அதன் பிறகு புதிய பொருத்தங்களில் நீங்கள் சேர்க்கப்படமாட்டீர்கள். "
            "தொடர்பு பகிர்வு தனி ஒப்புதல்; அது இல்லாமல் மருத்துவமனைகள் மறைக்கப்பட்ட தொலைபேசி எண்ணை மட்டுமே பார்க்கும். "
            "தனியுரிமை அமைப்புகளில் உங்கள் தரவை ஏற்றுமதி செய்யலாம், நீக்க கோரலாம்."
        ),
        "source_title": "LifeLink AI தனியுரிமை வடிவமைப்பு",
        "source_url": "/privacy",
        "reviewed": True,
    },
    {
        "slug": "emergency-guidance",
        "language": "en",
        "category": "emergency",
        "title": "Emergencies and LifeLink AI",
        "summary": "Call emergency services first; LifeLink AI is not an ambulance service.",
        "content": (
            "If someone is unconscious, bleeding heavily, has chest pain, or is in immediate danger, call local emergency services (India: 108 or 112) "
            "immediately. LifeLink AI helps coordinate verified hospital requests with consenting donors, but it cannot dispatch ambulances, guarantee "
            "blood availability, or replace medical care. Hospital staff verify emergency requests before donor invitations are sent."
        ),
        "source_title": "India emergency services",
        "source_url": "https://112.gov.in/",
        "reviewed": True,
    },
    {
        "slug": "appointment-workflow",
        "language": "en",
        "category": "platform",
        "title": "Booking and managing donation appointments",
        "summary": "Choose a slot, receive confirmation, reschedule if needed.",
        "content": (
            "After accepting an invitation, open the invitation or the appointments page and choose an available slot at the requesting facility. "
            "You will see a confirmation and a reminder notification. You can reschedule or cancel from the appointment card. "
            "The facility records attendance and the clinical outcome; only facility staff can complete a donation."
        ),
        "source_title": "LifeLink AI product guide",
        "source_url": "/about",
        "reviewed": True,
    },
    {
        "slug": "camp-registration",
        "language": "ta",
        "category": "platform",
        "title": "இரத்த தான முகாம்களில் பதிவு",
        "summary": "சரிபார்க்கப்பட்ட முகாம்களில் மட்டுமே பதிவு செய்யுங்கள்.",
        "content": (
            "முகாம் பக்கத்தில் சரிபார்க்கப்பட்ட, வெளியிடப்பட்ட முகாம்களை காணலாம். பதிவு செய்த பிறகு வருகைக்கான அறிவிப்பு வரும். "
            "வருகையை மருத்துவமனை பணியாளர்கள் பதிவு செய்வார்கள்; பங்கேற்பு சான்றிதழ் வழங்கப்படும். சான்றிதழ் மருத்துவ ஆவணம் அல்ல."
        ),
        "source_title": "LifeLink AI தயாரிப்பு வழிகாட்டி",
        "source_url": "/about",
        "reviewed": True,
    },
]
