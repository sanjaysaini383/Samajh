"""Builds the hand-authored Hindi reference Lesson Pack for the sample chapter
"Chemical Reactions and Equations", so the app demos fully without an API key.

Run from the repo root:  backend/.venv/Scripts/python.exe scripts/build_sample_pack.py
Output: backend/sample_data/lesson_pack_chemical_reactions_hi.json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from app.pipeline.runner import merge_glossary  # noqa: E402
from app.pipeline.segment import segment  # noqa: E402
from app.schemas import (  # noqa: E402
    MCQ,
    AdaptedSection,
    KeyTerm,
    LessonPack,
    ShortQuestion,
    StudyQuizPair,
    Usage,
    WorkedExample,
)

SOURCE = ROOT / "backend" / "sample_data" / "chemical_reactions.en.txt"
OUT = ROOT / "backend" / "sample_data" / "lesson_pack_chemical_reactions_hi.json"


def kt(term: str, translit: str, meaning: str) -> KeyTerm:
    return KeyTerm(term_en=term, transliteration=translit, meaning=meaning)


# Heading (Hindi), adapted paragraphs (one per source paragraph), key terms, fidelity
SECTIONS = [
    (
        "परिचय",
        [
            "अपने आस-पास देखिए। गर्म दिन में बाहर रखा दूध खट्टा हो जाता है। लोहे के गेट पर धीरे-धीरे भूरी, पपड़ीदार परत जम जाती है। चूल्हे पर खाना पकता है, और मोमबत्ती जलकर खत्म हो जाती है। इन सभी में एक नया पदार्थ बनता है, जिसके गुण पहले से अलग होते हैं। ऐसा बदलाव, जिसमें एक या अधिक पदार्थ बदलकर नए पदार्थ बन जाते हैं, chemical reaction (रासायनिक अभिक्रिया: वह प्रक्रिया जिसमें नए पदार्थ बनते हैं) कहलाता है। जिन पदार्थों से हम शुरू करते हैं, उन्हें reactants (अभिकारक: अभिक्रिया में भाग लेने वाले शुरुआती पदार्थ) कहते हैं, और जो नए पदार्थ बनते हैं उन्हें products (उत्पाद: अभिक्रिया से बने नए पदार्थ) कहते हैं।",
            "हमें कैसे पता चले कि chemical reaction हुई है? हम उसके संकेत देखते हैं। Chemical reaction में अवस्था (state) बदल सकती है, रंग बदल सकता है, कोई गैस निकल सकती है, या तापमान बदल सकता है। जब magnesium (मैग्नीशियम: एक चमकीली, हल्की धातु) की ribbon को हवा में जलाया जाता है, तो वह चौंधिया देने वाली सफेद लौ के साथ जलती है और सफेद पाउडर में बदल जाती है। यह पाउडर magnesium oxide (मैग्नीशियम ऑक्साइड) है, जो magnesium के हवा में मौजूद oxygen (ऑक्सीजन) से मिलने पर बनता है।",
        ],
        [
            kt("chemical reaction", "रासायनिक अभिक्रिया", "वह बदलाव जिसमें नए गुणों वाले नए पदार्थ बनते हैं"),
            kt("reactants", "अभिकारक", "अभिक्रिया में भाग लेने वाले शुरुआती पदार्थ"),
            kt("products", "उत्पाद", "अभिक्रिया से बने नए पदार्थ"),
            kt("magnesium oxide", "मैग्नीशियम ऑक्साइड", "magnesium के हवा में जलने से बना सफेद पाउडर"),
        ],
        0.98,
    ),
    (
        "रासायनिक समीकरण लिखना",
        [
            "किसी reaction को शब्दों में बताना लंबा हो जाता है। इसलिए रसायनज्ञ (chemists) एक छोटा रूप लिखते हैं, जिसे chemical equation (रासायनिक समीकरण: अभिक्रिया को संकेतों में लिखने का तरीका) कहते हैं। Magnesium के जलने का word-equation (शब्द-समीकरण) है: magnesium plus oxygen gives magnesium oxide, यानी magnesium और oxygen मिलकर magnesium oxide देते हैं। Reactants बाईं ओर लिखे जाते हैं और उनके बीच plus (+) का चिह्न होता है। Products दाईं ओर लिखे जाते हैं। Products की ओर इशारा करता हुआ तीर (arrow) अभिक्रिया की दिशा दिखाता है।",
            "नामों की जगह chemical formulae (रासायनिक सूत्र: पदार्थ को संकेतों में लिखने का तरीका, जैसे H2O) इस्तेमाल करने से समीकरण और छोटा हो जाता है: Mg + O2 → MgO. तीर (→) को \"gives\" यानी \"देता है\" पढ़ा जाता है। अब दोनों ओर के atoms (परमाणु) गिनिए। बाईं ओर oxygen के दो atoms हैं, पर दाईं ओर सिर्फ एक। यह समीकरण balanced (संतुलित) नहीं है। Law of conservation of mass (द्रव्यमान संरक्षण का नियम) के अनुसार, chemical reaction में पदार्थ न तो बनाया जा सकता है और न ही नष्ट किया जा सकता है। Reactants का कुल द्रव्यमान (mass) products के कुल द्रव्यमान के बराबर होना चाहिए, इसलिए हर element (तत्व) के atoms की संख्या दोनों ओर समान होनी चाहिए।",
        ],
        [
            kt("chemical equation", "रासायनिक समीकरण", "अभिक्रिया को संकेतों और सूत्रों में लिखने का छोटा रूप"),
            kt("chemical formula", "रासायनिक सूत्र", "किसी पदार्थ को तत्वों के संकेतों में लिखना, जैसे H2O"),
            kt("law of conservation of mass", "द्रव्यमान संरक्षण का नियम", "अभिक्रिया में पदार्थ न बनता है, न नष्ट होता है"),
            kt("atom", "परमाणु", "तत्व का सबसे छोटा कण"),
            kt("balanced equation", "संतुलित समीकरण", "जिसमें हर तत्व के परमाणु दोनों ओर बराबर हों"),
        ],
        0.97,
    ),
    (
        "रासायनिक समीकरण को संतुलित करना",
        [
            "Magnesium के समीकरण को balance करने के लिए हम MgO के आगे coefficient (गुणांक: सूत्र के आगे लिखी संख्या) 2 लगाते हैं: Mg + O2 → 2MgO. अब दोनों ओर oxygen के दो-दो atoms हैं, लेकिन दाईं ओर magnesium के दो atoms हैं और बाईं ओर सिर्फ एक। इसलिए हम Mg के आगे 2 लगाते हैं: 2Mg + O2 → 2MgO. अब समीकरण balanced है। याद रखिए, हम सूत्रों के आगे लिखे coefficients बदल सकते हैं, पर सूत्र के अंदर लिखे subscripts (पादांक: सूत्र में नीचे लिखी छोटी संख्या, जैसे O2 में 2) कभी नहीं बदल सकते, क्योंकि इससे पदार्थ ही बदल जाएगा।",
            "एक balanced equation में और जानकारी भी दी जा सकती है। Reactants और products की physical state (भौतिक अवस्था) को इन संकेतों से दिखाया जाता है: (s) solid यानी ठोस, (l) liquid यानी द्रव, (g) gas यानी गैस, और (aq) aqueous solution (जलीय विलयन: पानी में बना घोल)। उदाहरण: Zn(s) + H2SO4(aq) → ZnSO4(aq) + H2(g). अभिक्रिया की शर्तें, जैसे तापमान, दबाव या catalyst (उत्प्रेरक: वह पदार्थ जो अभिक्रिया की गति बदलता है पर खुद नहीं बदलता), तीर के ऊपर या नीचे लिखी जाती हैं।",
        ],
        [
            kt("coefficient", "गुणांक", "सूत्र के आगे लिखी संख्या, जो अणुओं की गिनती बताती है"),
            kt("subscript", "पादांक", "सूत्र में नीचे लिखी छोटी संख्या, जैसे O2 में 2"),
            kt("aqueous solution", "जलीय विलयन", "पानी में बना घोल, संकेत (aq)"),
            kt("catalyst", "उत्प्रेरक", "अभिक्रिया की गति बदलने वाला पदार्थ जो खुद नहीं बदलता"),
        ],
        0.98,
    ),
    (
        "रासायनिक अभिक्रियाओं के प्रकार",
        [
            "Combination reaction (संयोजन अभिक्रिया) में दो या अधिक reactants मिलकर एक ही product बनाते हैं। जब calcium oxide (कैल्शियम ऑक्साइड), जिसे quick lime (बिना बुझा चूना) भी कहते हैं, पानी में डाला जाता है, तो वह तेज़ी से अभिक्रिया करके calcium hydroxide (कैल्शियम हाइड्रॉक्साइड) यानी slaked lime (बुझा चूना) बनाता है और बहुत सारी ऊष्मा (heat) छोड़ता है: CaO(s) + H2O(l) → Ca(OH)2(aq). Slaked lime के घोल से दीवारों की सफेदी (whitewash) की जाती है। यह हवा की carbon dioxide से धीरे-धीरे अभिक्रिया करके दीवारों पर calcium carbonate (कैल्शियम कार्बोनेट) की पतली, चमकदार परत बना देता है।",
            "Decomposition reaction (अपघटन अभिक्रिया) इसका उल्टा है। इसमें एक ही reactant टूटकर दो या अधिक सरल products बनाता है। जब ferrous sulphate (फेरस सल्फेट) के crystals को गर्म किया जाता है, तो उनका हरा रंग चला जाता है और वे ferric oxide (फेरिक ऑक्साइड), sulphur dioxide (सल्फर डाइऑक्साइड) और sulphur trioxide (सल्फर ट्राइऑक्साइड) में टूट जाते हैं। जिस decomposition के लिए ऊष्मा चाहिए, उसे thermal decomposition (तापीय अपघटन) कहते हैं। Decomposition बिजली से भी हो सकता है, जैसे electrolysis (विद्युत-अपघटन) में पानी hydrogen और oxygen में टूटता है; और प्रकाश से भी, जैसे silver chloride (सिल्वर क्लोराइड) धूप में स्लेटी (grey) हो जाता है। यही आखिरी अभिक्रिया black and white photography में इस्तेमाल होती है।",
            "Displacement reaction (विस्थापन अभिक्रिया) में एक अधिक reactive (क्रियाशील) element किसी कम reactive element को उसके compound (यौगिक) से हटा देता है। जब लोहे (iron) की कील को copper sulphate (कॉपर सल्फेट) के नीले घोल में रखा जाता है, तो कील भूरी हो जाती है और घोल हल्का हरा हो जाता है: Fe(s) + CuSO4(aq) → FeSO4(aq) + Cu(s). Iron ने copper sulphate से copper को हटा दिया है, क्योंकि iron, copper से अधिक reactive है।",
            "Double displacement reaction (द्विविस्थापन अभिक्रिया) में दो compounds आपस में अपने ions (आयन: आवेश वाले कण) की अदला-बदली करके दो नए compounds बनाते हैं। जब sodium sulphate (सोडियम सल्फेट) और barium chloride (बेरियम क्लोराइड) के घोल मिलाए जाते हैं, तो barium sulphate (बेरियम सल्फेट) नाम का एक सफेद, insoluble (अघुलनशील: जो पानी में न घुले) पदार्थ बनता है: Na2SO4(aq) + BaCl2(aq) → BaSO4(s) + 2NaCl(aq). घोल से अलग होकर नीचे बैठने वाले insoluble ठोस को precipitate (अवक्षेप) कहते हैं, और ऐसी अभिक्रिया को precipitation reaction (अवक्षेपण अभिक्रिया) भी कहते हैं।",
        ],
        [
            kt("combination reaction", "संयोजन अभिक्रिया", "दो या अधिक reactants मिलकर एक product बनाते हैं"),
            kt("decomposition reaction", "अपघटन अभिक्रिया", "एक reactant टूटकर दो या अधिक सरल products बनाता है"),
            kt("thermal decomposition", "तापीय अपघटन", "ऊष्मा से होने वाला अपघटन"),
            kt("electrolysis", "विद्युत-अपघटन", "बिजली से किसी पदार्थ का टूटना"),
            kt("displacement reaction", "विस्थापन अभिक्रिया", "अधिक reactive element कम reactive element को compound से हटाता है"),
            kt("double displacement reaction", "द्विविस्थापन अभिक्रिया", "दो compounds आपस में ions बदलते हैं"),
            kt("precipitate", "अवक्षेप", "घोल से अलग होने वाला insoluble ठोस"),
            kt("quick lime", "बिना बुझा चूना", "calcium oxide, CaO"),
            kt("slaked lime", "बुझा चूना", "calcium hydroxide, Ca(OH)2"),
        ],
        0.96,
    ),
    (
        "ऑक्सीकरण और अपचयन",
        [
            "अगर अभिक्रिया के दौरान कोई पदार्थ oxygen पाता है या hydrogen खोता है, तो कहते हैं कि वह oxidised (ऑक्सीकृत) हुआ है। अगर कोई पदार्थ oxygen खोता है या hydrogen पाता है, तो कहते हैं कि वह reduced (अपचयित) हुआ है। जब copper (तांबा) के पाउडर को गर्म किया जाता है, तो उस पर काले copper oxide (कॉपर ऑक्साइड) की परत चढ़ जाती है, क्योंकि copper ने oxygen पा लिया है: 2Cu + O2 → 2CuO. अगर इस गर्म, काले copper oxide के ऊपर से hydrogen गैस गुज़ारी जाए, तो काली परत फिर से भूरी हो जाती है, क्योंकि copper oxide ने oxygen खो दिया है: CuO + H2 → Cu + H2O. यहाँ copper oxide reduced हुआ और hydrogen oxidised हुई। जिस अभिक्रिया में एक पदार्थ oxidised होता है और दूसरा reduced, उसे redox reaction (रेडॉक्स अभिक्रिया: oxidation और reduction एक साथ) कहते हैं।",
        ],
        [
            kt("oxidation", "ऑक्सीकरण", "oxygen पाना या hydrogen खोना"),
            kt("reduction", "अपचयन", "oxygen खोना या hydrogen पाना"),
            kt("redox reaction", "रेडॉक्स अभिक्रिया", "जिसमें oxidation और reduction एक साथ होते हैं"),
        ],
        0.98,
    ),
    (
        "दैनिक जीवन में ऑक्सीकरण के प्रभाव",
        [
            "Corrosion (संक्षारण) हवा, नमी या रसायनों के असर से किसी धातु (metal) का धीरे-धीरे खाए जाते जाना है। लोहे में rusting (जंग लगना) इसका सबसे जाना-पहचाना उदाहरण है: iron, oxygen और पानी से अभिक्रिया करके लाल-भूरी rust (जंग) बनाता है। Corrosion से कारों की body, पुल, रेलिंग और जहाज़ खराब होते हैं, और इस नुकसान की मरम्मत में बहुत खर्च आता है। Rusting रोकने के लिए paint करना, तेल लगाना और galvanising (गैल्वनीकरण: लोहे पर zinc की परत चढ़ाना) किया जाता है।",
            "Rancidity (विकृतगंधिता) वसा (fats) और तेलों के oxidised होने पर उनके स्वाद और गंध में आने वाला बदलाव है। खाद्य कंपनियाँ वसा वाले खाने में antioxidants (प्रतिऑक्सीकारक: oxidation को धीमा करने वाले पदार्थ) नाम के पदार्थ मिलाती हैं, ताकि यह बदलाव धीमा हो। Chips के पैकेट में अक्सर nitrogen गैस भरी जाती है, ताकि chips का oxygen से संपर्क न हो। खाने को airtight (हवाबंद) डिब्बों में और refrigerator में रखने से भी oxidation धीमा हो जाता है।",
        ],
        [
            kt("corrosion", "संक्षारण", "हवा, नमी या रसायनों से धातु का धीरे-धीरे खाए जाना"),
            kt("rusting", "जंग लगना", "iron का oxygen और पानी से अभिक्रिया करके rust बनाना"),
            kt("galvanising", "गैल्वनीकरण", "लोहे पर zinc की परत चढ़ाना"),
            kt("rancidity", "विकृतगंधिता", "वसा और तेलों के oxidised होने पर स्वाद-गंध का बदलना"),
            kt("antioxidant", "प्रतिऑक्सीकारक", "oxidation को धीमा करने वाला पदार्थ"),
        ],
        0.97,
    ),
]

SUMMARY = [
    "Chemical reaction में reactants बदलकर नए गुणों वाले products बनते हैं; इसके संकेत हैं अवस्था, रंग या तापमान में बदलाव और गैस का निकलना।",
    "Chemical equation अभिक्रिया का छोटा रूप है; law of conservation of mass के कारण उसे balance करना ज़रूरी है, जिसके लिए coefficients बदलते हैं, subscripts नहीं।",
    "(s), (l), (g) और (aq) संकेत पदार्थों की physical state बताते हैं, और तापमान, दबाव या catalyst जैसी शर्तें तीर के ऊपर या नीचे लिखी जाती हैं।",
    "अभिक्रियाओं के मुख्य प्रकार हैं combination, decomposition (ऊष्मा, बिजली या प्रकाश से), displacement और double displacement, जिसमें precipitate बन सकता है।",
    "Oxygen पाना oxidation और oxygen खोना reduction है; दोनों साथ हों तो redox reaction; दैनिक जीवन में इसके प्रभाव corrosion (जंग) और rancidity हैं।",
]

EXAMPLES = [
    WorkedExample(
        title="समीकरण को balance करना",
        problem="Hydrogen और oxygen मिलकर पानी बनाते हैं: H2 + O2 → H2O. इस समीकरण को balance कीजिए।",
        steps=[
            "बाईं ओर: H के 2 atoms, O के 2 atoms। दाईं ओर: H के 2 atoms, O का 1 atom। Oxygen असंतुलित है।",
            "H2O के आगे 2 लगाइए: H2 + O2 → 2H2O. अब दाईं ओर O के 2 atoms हैं, पर H के 4 atoms हो गए।",
            "H2 के आगे 2 लगाइए: 2H2 + O2 → 2H2O. अब H: 4 = 4 और O: 2 = 2।",
            "ध्यान दीजिए, हमने सिर्फ coefficients बदले, H2O का subscript नहीं।",
        ],
        answer="2H2 + O2 → 2H2O",
    ),
    WorkedExample(
        title="अभिक्रिया का प्रकार पहचानना",
        problem="Zn(s) + CuSO4(aq) → ZnSO4(aq) + Cu(s) किस प्रकार की अभिक्रिया है? कारण बताइए।",
        steps=[
            "देखिए कि क्या हो रहा है: zinc (Zn) एक element है और copper sulphate एक compound।",
            "अभिक्रिया के बाद zinc, copper की जगह compound में आ गया और copper अलग निकल गया।",
            "एक अधिक reactive element ने कम reactive element को उसके compound से हटाया; यही displacement reaction की परिभाषा है।",
        ],
        answer="यह displacement reaction है, क्योंकि zinc, copper से अधिक reactive है और उसे copper sulphate से हटा देता है।",
    ),
]

PRACTICE_MCQS = [
    MCQ(id="q1", concept="balancing equations", question="समीकरण Mg + O2 → MgO को balance करने का सही तरीका क्या है?",
        options=["MgO को MgO2 लिख देना", "Mg के आगे 2 और MgO के आगे 2 लगाना", "O2 को O लिख देना", "कुछ नहीं, समीकरण पहले से balanced है"],
        answer_index=1, explanation="Subscripts कभी नहीं बदलते; coefficients बदलकर 2Mg + O2 → 2MgO मिलता है।"),
    MCQ(id="q2", concept="combination reaction", question="CaO(s) + H2O(l) → Ca(OH)2(aq) किस प्रकार की अभिक्रिया है?",
        options=["Decomposition reaction", "Displacement reaction", "Combination reaction", "Double displacement reaction"],
        answer_index=2, explanation="दो reactants मिलकर एक ही product बना रहे हैं, इसलिए यह combination reaction है।"),
    MCQ(id="q3", concept="displacement reaction", question="लोहे की कील को copper sulphate के घोल में रखने पर घोल का रंग कैसा हो जाता है?",
        options=["नीला ही रहता है", "हल्का हरा", "काला", "रंगहीन"],
        answer_index=1, explanation="Iron, copper को हटाकर ferrous sulphate बनाता है, जिसका घोल हल्का हरा होता है।"),
    MCQ(id="q4", concept="oxidation and reduction", question="CuO + H2 → Cu + H2O में कौन-सा पदार्थ oxidised हो रहा है?",
        options=["CuO", "H2", "Cu", "H2O"],
        answer_index=1, explanation="Hydrogen ने oxygen पाकर H2O बनाया, इसलिए hydrogen oxidised हुई; CuO ने oxygen खोया, इसलिए वह reduced हुआ।"),
    MCQ(id="q5", concept="precipitation reaction", question="Na2SO4 और BaCl2 के घोल मिलाने पर जो सफेद ठोस बनता है, उसे क्या कहते हैं?",
        options=["Catalyst", "Precipitate", "Reactant", "Electrolyte"],
        answer_index=1, explanation="घोल से अलग होने वाले insoluble ठोस (यहाँ BaSO4) को precipitate कहते हैं।"),
]

PRACTICE_SHORT = [
    ShortQuestion(concept="signs of chemical reaction", question="Chemical reaction होने के कोई तीन संकेत लिखिए।",
                  model_answer="अवस्था में बदलाव, रंग में बदलाव, गैस का निकलना और तापमान में बदलाव chemical reaction के संकेत हैं (कोई तीन)।"),
    ShortQuestion(concept="thermal decomposition", question="Thermal decomposition क्या है? एक उदाहरण दीजिए।",
                  model_answer="जिस decomposition reaction के लिए ऊष्मा चाहिए, उसे thermal decomposition कहते हैं। उदाहरण: ferrous sulphate को गर्म करने पर वह ferric oxide, sulphur dioxide और sulphur trioxide में टूट जाता है।"),
    ShortQuestion(concept="corrosion prevention", question="लोहे को जंग से बचाने के दो तरीके बताइए।",
                  model_answer="Paint करना, तेल लगाना या galvanising (zinc की परत चढ़ाना) लोहे को rusting से बचाते हैं।"),
]

STUDY_PAIRS = [
    StudyQuizPair(
        concept="law of conservation of mass",
        before=MCQ(id="b1", concept="law of conservation of mass", question="Why must a chemical equation be balanced?",
                   options=["Because reactants are always heavier than products", "Because matter can neither be created nor destroyed in a reaction", "Because the arrow must point to the right", "Because gases escape during a reaction"],
                   answer_index=1, explanation="The law of conservation of mass requires equal atoms of each element on both sides."),
        after=MCQ(id="a1", concept="law of conservation of mass", question="किसी chemical equation में हर element के atoms की संख्या दोनों ओर बराबर क्यों होनी चाहिए?",
                  options=["क्योंकि products हमेशा reactants से हल्के होते हैं", "क्योंकि तीर हमेशा दाईं ओर होता है", "क्योंकि अभिक्रिया में पदार्थ न बनता है, न नष्ट होता है", "क्योंकि गैस बाहर निकल जाती है"],
                  answer_index=2, explanation="Law of conservation of mass के अनुसार कुल द्रव्यमान समान रहता है, इसलिए atoms की संख्या भी समान रहनी चाहिए।"),
    ),
    StudyQuizPair(
        concept="state symbols",
        before=MCQ(id="b2", concept="state symbols", question="In Zn(s) + H2SO4(aq) → ZnSO4(aq) + H2(g), what does (aq) mean?",
                   options=["A solid", "A gas", "A solution in water", "A liquid metal"],
                   answer_index=2, explanation="(aq) stands for aqueous solution, a solution in water."),
        after=MCQ(id="a2", concept="state symbols", question="NaCl(aq) में (aq) का क्या अर्थ है?",
                  options=["ठोस", "पानी में बना घोल", "गैस", "शुद्ध द्रव"],
                  answer_index=1, explanation="(aq) का अर्थ aqueous solution यानी पानी में बना घोल है।"),
    ),
    StudyQuizPair(
        concept="decomposition reaction",
        before=MCQ(id="b3", concept="decomposition reaction", question="Which of these is a decomposition reaction?",
                   options=["CaO + H2O → Ca(OH)2", "2H2O → 2H2 + O2 (by electricity)", "Fe + CuSO4 → FeSO4 + Cu", "Na2SO4 + BaCl2 → BaSO4 + 2NaCl"],
                   answer_index=1, explanation="A single reactant (water) breaks into simpler products; this electrolysis is a decomposition."),
        after=MCQ(id="a3", concept="decomposition reaction", question="इनमें से decomposition reaction कौन-सी है?",
                  options=["2Mg + O2 → 2MgO", "Zn + CuSO4 → ZnSO4 + Cu", "2AgCl → 2Ag + Cl2 (धूप में)", "CaO + H2O → Ca(OH)2"],
                  answer_index=2, explanation="एक ही reactant (silver chloride) प्रकाश से टूटकर सरल products बना रहा है।"),
    ),
    StudyQuizPair(
        concept="displacement reaction",
        before=MCQ(id="b4", concept="displacement reaction", question="Iron displaces copper from copper sulphate solution because:",
                   options=["Copper is more reactive than iron", "Iron is more reactive than copper", "Iron is heavier than copper", "Copper sulphate is insoluble"],
                   answer_index=1, explanation="A more reactive element displaces a less reactive one from its compound."),
        after=MCQ(id="a4", concept="displacement reaction", question="Zinc, copper sulphate के घोल से copper को हटा देता है। इसका कारण क्या है?",
                  options=["Zinc, copper से भारी है", "Copper sulphate पानी में नहीं घुलता", "Zinc, copper से अधिक reactive है", "Copper, zinc से अधिक reactive है"],
                  answer_index=2, explanation="अधिक reactive element कम reactive element को उसके compound से हटा देता है।"),
    ),
    StudyQuizPair(
        concept="oxidation and reduction",
        before=MCQ(id="b5", concept="oxidation and reduction", question="In 2Cu + O2 → 2CuO, copper is:",
                   options=["Reduced, because it loses oxygen", "Oxidised, because it gains oxygen", "Oxidised, because it gains hydrogen", "Neither oxidised nor reduced"],
                   answer_index=1, explanation="Gaining oxygen is oxidation."),
        after=MCQ(id="a5", concept="oxidation and reduction", question="CuO + H2 → Cu + H2O में copper oxide के साथ क्या हो रहा है?",
                  options=["वह oxidised हो रहा है, क्योंकि उसे oxygen मिल रही है", "वह reduced हो रहा है, क्योंकि वह oxygen खो रहा है", "वह catalyst का काम कर रहा है", "उसमें कोई बदलाव नहीं हो रहा"],
                  answer_index=1, explanation="Oxygen खोना reduction है, इसलिए copper oxide reduced हो रहा है।"),
    ),
]


def build() -> LessonPack:
    text = SOURCE.read_text(encoding="utf-8")
    raw_sections = segment(text)
    assert len(raw_sections) == len(SECTIONS), f"segmenter gave {len(raw_sections)} sections, pack has {len(SECTIONS)}"
    sections: list[AdaptedSection] = []
    for i, (raw, (heading, adapted, terms, fidelity)) in enumerate(zip(raw_sections, SECTIONS)):
        assert len(raw.paragraphs) == len(adapted), f"S{i + 1}: {len(raw.paragraphs)} source vs {len(adapted)} adapted paragraphs"
        sections.append(
            AdaptedSection(
                id=f"S{i + 1}",
                index=i,
                heading_en=raw.heading_en,
                heading=heading,
                source_paragraphs=raw.paragraphs,
                adapted_paragraphs=adapted,
                key_terms=terms,
                fidelity=fidelity,
                status="ready",
            )
        )
    return LessonPack(
        id="sample-chem-hi",
        title="Chemical Reactions and Equations",
        language="hi",
        language_name="Hindi",
        language_native="हिन्दी",
        reading_level="standard",
        status="ready",
        stage="done",
        progress=["segment", "adapt", "verify", "enrich", "assess"],
        created_at="2026-12-11T00:00:00+00:00",
        source_text=text,
        source_chars=len(text),
        sections=sections,
        summary=SUMMARY,
        examples=EXAMPLES,
        practice_mcqs=PRACTICE_MCQS,
        practice_short=PRACTICE_SHORT,
        glossary=merge_glossary(sections),
        study_pairs=STUDY_PAIRS,
        model="reference",
        provider="reference",
        usage=Usage(),
        is_sample=True,
    )


if __name__ == "__main__":
    pack = build()
    OUT.write_text(json.dumps(pack.model_dump(), ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"wrote {OUT} ({OUT.stat().st_size // 1024} KB, {len(pack.sections)} sections, {len(pack.glossary)} glossary terms)")
