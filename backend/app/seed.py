"""Facts collected from midm-website-v3.vercel.app on 2026-12-29.
They were read through a page-summarising fetch tool, not copied verbatim, so an
MIDM administrator should check and approve each one (Admin > Knowledge base)."""
COLLECTED = "2026-12-29"
S = "https://midm-website-v3.vercel.app/"
DM = S + "courses/digital-marketing"
CONTACT = S + "contact"
REFUND = S + "refund-policy"
PLACE = S + "placements"
SEO = S + "courses/seo"
PPC = S + "courses/google-ppc"
WA = S + "courses/web-analytics"
SMM = S + "courses/social-media-marketing"
PERF = S + "courses/performance-marketing"
PRIV = S + "privacy-policy"

# topic: (title, source url, {en, hi, mr})
ANSWERS = {
    "fee": ("Course fees", DM, {
        "en": 'The website lists the full Digital Marketing course at ₹20,000 in Pune and ₹32,000 in Mumbai. I have no verified fee for other courses. Please confirm with MIDM: 9011073741.',
        "hi": 'वेबसाइट के अनुसार पूरे Digital Marketing कोर्स की फीस पुणे में ₹20,000 और मुंबई में ₹32,000 है। अन्य कोर्स की पुष्ट फीस मेरे पास नहीं है। पुष्टि करें: 9011073741।',
        "mr": 'वेबसाइटनुसार पूर्ण Digital Marketing कोर्सची फी पुण्यात ₹20,000 आणि मुंबईत ₹32,000 आहे. इतर कोर्सची खात्रीशीर फी माझ्याकडे नाही. खात्री करा: 9011073741.'}),
    "discount": ("Discounts", DM, {
        "en": "I have no verified information about any discount. Please confirm current offers with MIDM: 9011073741.",
        "hi": "किसी भी छूट की पुष्ट जानकारी मेरे पास नहीं है। मौजूदा ऑफ़र के लिए MIDM से पूछें: 9011073741.",
        "mr": "कोणत्याही सवलतीची खात्रीशीर माहिती माझ्याकडे नाही. सध्याच्या ऑफरसाठी MIDM ला विचारा: 9011073741."}),
    "course": ("Courses", S, {
        "en": 'MIDM offers 17 courses, including Digital Marketing, Advanced SEO, Performance Marketing, AEO, GEO, E-commerce, WordPress, Social Media, Google Ads, Web Analytics, Email, Affiliate, Brand, Project, Election Management and HR Analytics. Details: 9011073741.',
        "hi": 'MIDM में 17 कोर्स हैं, जैसे Digital Marketing, SEO, Performance Marketing, AEO, GEO, E-commerce, WordPress, Social Media, Google Ads, Web Analytics, Project Management और HR Analytics। जानकारी: 9011073741।',
        "mr": 'MIDM मध्ये 17 कोर्स आहेत, जसे Digital Marketing, SEO, Performance Marketing, AEO, GEO, E-commerce, WordPress, Social Media, Google Ads, Web Analytics, Project Management आणि HR Analytics. माहिती: 9011073741.'}),
    "batch": ("Batch timings", DM, {
        "en": 'Weekdays: 8:00–9:30 AM, 10:30 AM–12:30 PM, 2:00–4:00 PM, 7:00–8:30 PM. Weekend: 4:30–6:00 PM. Batches run 2 months, in Pune classrooms or live online. Ask for the next start date: 9011073741.',
        "hi": 'सोमवार–शुक्रवार: 8:00–9:30 AM, 10:30 AM–12:30 PM, 2:00–4:00 PM, 7:00–8:30 PM। वीकेंड: 4:30–6:00 PM। बैच 2 महीने की है। अगली तारीख पूछें: 9011073741।',
        "mr": 'सोमवार–शुक्रवार: 8:00–9:30 AM, 10:30 AM–12:30 PM, 2:00–4:00 PM, 7:00–8:30 PM. वीकेंड: 4:30–6:00 PM. बॅच 2 महिन्यांची आहे. पुढील तारीख विचारा: 9011073741.'}),
    "placement": ("Placement assistance", PLACE, {
        "en": 'MIDM offers placement assistance (resume, portfolio, mock interviews, referrals) until you are hired. Its figures of 8,000+ placements and 100+ recruiting partners are its own claims. A job is not guaranteed. Contact: 9011073741.',
        "hi": 'MIDM नौकरी लगने तक प्लेसमेंट सहायता देता है (resume, portfolio, mock interview, referrals)। 8,000+ placements संस्थान का अपना दावा है; नौकरी की गारंटी नहीं। संपर्क: 9011073741।',
        "mr": 'MIDM नोकरी मिळेपर्यंत प्लेसमेंट सहाय्य देते (resume, portfolio, mock interview, referrals). 8,000+ placements हा संस्थेचा स्वतःचा दावा आहे; नोकरीची हमी नाही. संपर्क: 9011073741.'}),
    "salary": ("Salary", DM, {
        "en": 'MIDM publishes a Pune range of ₹1.5–8.5 lakh a year for up to 6 years of experience (average about ₹4.5 lakh). This is not a promise; it depends on your skills. Contact: 9011073741.',
        "hi": 'MIDM के अनुसार पुणे में 6 साल तक के अनुभव पर ₹1.5–8.5 लाख सालाना (औसत लगभग ₹4.5 लाख)। यह वादा नहीं है। संपर्क: 9011073741।',
        "mr": 'MIDM नुसार पुण्यात 6 वर्षांपर्यंत अनुभवासाठी वार्षिक ₹1.5–8.5 लाख (सरासरी सुमारे ₹4.5 लाख). हे आश्वासन नाही. संपर्क: 9011073741.'}),
    "branch": ("Branches", CONTACT, {
        "en": 'Main centre: 1st Floor, Saileen Building, near Ranka Jewellers, Erandwane (Karve Road), Pune 411004. There are also JM Road and Satara Road classrooms; call for their addresses: 9011073741.',
        "hi": 'मुख्य केंद्र: 1st Floor, Saileen Building, Ranka Jewellers के पास, Erandwane (Karve Road), पुणे 411004। JM Road और Satara Road के पते के लिए कॉल करें: 9011073741।',
        "mr": 'मुख्य केंद्र: 1st Floor, Saileen Building, Ranka Jewellers जवळ, Erandwane (Karve Road), पुणे 411004. JM Road आणि Satara Road च्या पत्त्यासाठी कॉल करा: 9011073741.'}),
    "demo": ("Free demo", DM, {
        "en": "Yes, MIDM's website offers a free demo session. To book one, call 9011073741 or use the enquiry form.",
        "hi": "हाँ, MIDM की वेबसाइट पर मुफ़्त डेमो सेशन की सुविधा बताई गई है। बुक करने के लिए 9011073741 पर कॉल करें या enquiry form भरें।",
        "mr": "होय, MIDM च्या वेबसाइटवर मोफत डेमो सेशन दिले आहे. बुक करण्यासाठी 9011073741 वर कॉल करा किंवा enquiry form भरा."}),
    "certificate": ("Certification", DM, {
        "en": 'You receive an institute certificate after clearing the tests, plus an internship certificate. The site mentions 17+ certifications, including preparation for 8 Google Ads exams. Contact: 9011073741.',
        "hi": 'टेस्ट पास करने पर संस्थान और इंटर्नशिप सर्टिफिकेट मिलते हैं। साइट पर 17+ certifications (8 Google Ads exams की तैयारी सहित) बताई गई हैं। संपर्क: 9011073741।',
        "mr": 'चाचणी उत्तीर्ण झाल्यावर संस्थेचे आणि इंटर्नशिप प्रमाणपत्र मिळते. साइटवर 17+ certifications (8 Google Ads exams च्या तयारीसह) नमूद आहेत. संपर्क: 9011073741.'}),
    "refund": ("Refund policy", REFUND, {
        "en": 'Before classes start: full refund. Within 7 days of starting: refund minus ₹3,000. More than 2 months after joining: no refund. Between 7 days and 2 months, contact the office first. The fee receipt is needed; payment is made 45 days after the application. Contact: 9011073741.',
        "hi": 'क्लास से पहले: पूरा रिफंड। शुरू होने के 7 दिन में: ₹3,000 काटकर। 2 महीने बाद: रिफंड नहीं। बीच की अवधि के लिए पहले ऑफिस से पूछें। रसीद ज़रूरी; भुगतान आवेदन के 45 दिन बाद। संपर्क: 9011073741।',
        "mr": 'क्लासपूर्वी: पूर्ण परतावा. सुरू झाल्यापासून 7 दिवसांत: ₹3,000 वजा करून. 2 महिन्यांनंतर: परतावा नाही. मधल्या काळासाठी आधी ऑफिसला विचारा. पावती आवश्यक; परतावा अर्जानंतर 45 दिवसांनी. संपर्क: 9011073741.'}),
    "admission": ("Admission", DM, {
        "en": 'You need to have completed 12th and know basic computer and internet use. A basic laptop is enough, and MIDM can help arrange one. Minimum age is 16. midm.co.in says fees can be paid in two instalments: 50% at enrolment, 50% after one month. To apply or book a free demo: 9011073741.',
        "hi": '12वीं पास और बेसिक कंप्यूटर व इंटरनेट जानकारी चाहिए। बेसिक लैपटॉप काफ़ी है। न्यूनतम उम्र 16 वर्ष। midm.co.in के अनुसार फीस दो किस्तों में दे सकते हैं: 50% दाखिले पर, 50% एक महीने बाद। आवेदन या मुफ़्त डेमो के लिए: 9011073741।',
        "mr": '12वी पूर्ण आणि मूलभूत संगणक व इंटरनेट ज्ञान हवे. साधा लॅपटॉप पुरेसा आहे. किमान वय 16 वर्षे. midm.co.in नुसार फी दोन हप्त्यांत भरता येते: 50% प्रवेशावेळी, 50% एका महिन्यानंतर. अर्ज किंवा मोफत डेमोसाठी: 9011073741.'}),
    "mode": ("Online and offline", DM, {
        "en": "Yes. The website lists online, offline and hybrid sessions, with daily session recordings. Missed classes can be attended in a later batch at no extra charge.",
        "hi": "हाँ। वेबसाइट पर online, offline और hybrid सेशन बताए गए हैं, साथ में रोज़ की रिकॉर्डिंग। छूटी क्लास अगली बैच में बिना अतिरिक्त शुल्क कर सकते हैं।",
        "mr": "होय. वेबसाइटवर online, offline आणि hybrid सेशन दिले आहेत, रोजच्या रेकॉर्डिंगसह. चुकलेले क्लास पुढील बॅचमध्ये अतिरिक्त शुल्काशिवाय करता येतात."}),
    "contact": ("Contact", CONTACT, {
        "en": 'Phone / WhatsApp: +91 9011073741. Email: midm@midm.co.in. Counsellors: 9:30 AM – 7:00 PM. Call: 9011073741.',
        "hi": 'फोन / WhatsApp: +91 9011073741। ईमेल: midm@midm.co.in। समय: 9:30 AM – 7:00 PM। कॉल: 9011073741।',
        "mr": 'फोन / WhatsApp: +91 9011073741. ईमेल: midm@midm.co.in. वेळ: 9:30 AM – 7:00 PM. कॉल: 9011073741.'}),
    "trainer": ("Trainers", PERF, {
        "en": 'The website names Harshad Mane (Director, 14+ years), Niranjan Joshi and Sindiya A. (trainers), and B. Inamdar (HR and placement). Ask who teaches your batch: 9011073741.',
        "hi": 'वेबसाइट पर Harshad Mane (Director, 14+ वर्ष), Niranjan Joshi और Sindiya A. (trainers), B. Inamdar (HR, placement) के नाम हैं। अपनी बैच के बारे में पूछें: 9011073741।',
        "mr": 'वेबसाइटवर Harshad Mane (Director, 14+ वर्षे), Niranjan Joshi आणि Sindiya A. (trainers), B. Inamdar (HR, placement) यांची नावे आहेत. तुमच्या बॅचबद्दल विचारा: 9011073741.'}),
    "privacy": ("Privacy policy", PRIV, {
        "en": "Please read MIDM's privacy policy at https://midm-website-v3.vercel.app/privacy-policy. Questions: midm@midm.co.in or 9011073741.",
        "hi": 'MIDM की privacy policy यहाँ पढ़ें: https://midm-website-v3.vercel.app/privacy-policy। सवाल: midm@midm.co.in या 9011073741।',
        "mr": 'MIDM ची privacy policy येथे वाचा: https://midm-website-v3.vercel.app/privacy-policy. प्रश्न: midm@midm.co.in किंवा 9011073741.'}),
}

COURSES = [
    dict(slug="digital-marketing", name="Digital Marketing", url=DM,
         purpose="Broad training across the main online marketing channels",
         topics=["SEO", "Content marketing", "WordPress", "Google Analytics and Search Console", "Social media marketing and ads", "Google PPC", "Email, SMS and WhatsApp marketing", "Freelancing and interview preparation"],
         skills="Planning and running campaigns across search, social and email", applications="Business promotion, campaigns, freelancing", career="General digital marketing roles"),
    dict(slug="seo", name="SEO", url=SEO,
         purpose="Improve a website's visibility in unpaid search results",
         topics=["Keyword research", "On-page and off-page optimisation", "Website structure and speed", "Google Search Console", "SEO tools", "Algorithm updates"],
         skills="Keyword research, site auditing, optimisation", applications="Growing organic website traffic", career="SEO and content roles"),
    dict(slug="google-ppc", name="Google PPC", url=PPC,
         purpose="Run paid advertising on Google",
         topics=["Google Ads account setup", "Keyword targeting", "Ad creation", "Landing page optimisation", "Performance tracking"],
         skills="Ad setup, bidding, conversion tracking", applications="Paid lead generation and sales campaigns", career="Paid search and performance roles"),
    dict(slug="web-analytics", name="Web Analytics", url=WA,
         purpose="Measure and interpret website behaviour",
         topics=["Google Analytics setup", "Google Tag Manager", "Metrics and dimensions", "Reporting", "Conversion funnels and A/B testing"],
         skills="Measurement setup, analysis, reporting", applications="Deciding what to improve using data", career="Analytics and reporting roles"),
    dict(slug="social-media", name="Social Media Marketing", url=SMM,
         purpose="Build audiences and advertise on social platforms",
         topics=["Social strategy", "Content creation", "Social advertising", "Community management", "Analytics"],
         skills="Content planning, social ads, community handling", applications="Brand pages and social campaigns", career="Social media roles"),
    dict(slug="performance", name="Performance Marketing", url=PERF,
         purpose="Marketing measured and optimised against results",
         topics=["Campaign strategy", "Paid search", "Social performance ads", "Affiliate and email marketing", "Conversion rate optimisation", "Scaling"],
         skills="Campaign optimisation and measurement", applications="Lead and sales campaigns", career="Performance marketing roles"),
]

CONFLICTS = [
    ("Course fees", "No course fee on the official course pages (only a generic ₹99–₹6,00,000 market range). A third-party listing shows ₹12,000 for Digital Marketing; it is not official and is not used."),
    ("Branch list", "Contact page: Karve Road, Satara Road, JM Road. Menu: Viman Nagar, Deccan, Tilak Road, Kothrud, Hadapsar. FAQ: Nalstop Kothrud, JM Road, Sahakarnagar."),
    ("Programme start date", "Pages show 15 Feb 2025, 15 Feb 2026 and 24 Mar 2026. All are past; treated as historical."),
    ("Google certification count", "Pages say 6, 8, 9 or 17+."),
    ("Email address", "midmpune@gmail.com and midm@midm.co.in both appear."),
    ("Refund policy gap", "Nothing is stated for withdrawals between day 7 and month 2."),
    ("Duration", "FAQ says 1–3 months; batch tables say 2 months."),
    ("Placement and rating claims", "100% assistance, 8000+ placements, 4.9/5 from 34,512 students are self-reported."),
]
