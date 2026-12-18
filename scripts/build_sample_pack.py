"""Builds the hand-authored Hindi reference Lesson Pack for the sample chapter "Chemical Reactions
and Equations", so the app demos the three rungs without credentials.

Rung 1 (Hindi explanation) and rung 2 (simplified English) were written by the team, with terms
from backend/glossary/hi.csv. The pipeline's own deterministic checks (pipeline/checks.py) are run on
every hand-written rung, so an altered equation, a dropped number or a missing glossary term would
fail the build.

Run from the repo root:  backend/.venv/Scripts/python.exe scripts/build_sample_pack.py
Output: backend/sample_data/lesson_pack_chemical_reactions_hi.json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from app.glossary import Glossary  # noqa: E402
from app.pipeline.checks import check_paragraph  # noqa: E402
from app.pipeline.items import build_item  # noqa: E402
from app.pipeline.mask import apply_spans  # noqa: E402
from app.pipeline.runner import build_sections, compute_stats, masked_source, merge_terms, spans_of  # noqa: E402
from app.schemas import Checks, Gloss, ItemOut, LessonPack, TermUse, Usage  # noqa: E402

SOURCE = ROOT / "backend" / "sample_data" / "chemical_reactions.en.txt"
OUT = ROOT / "backend" / "sample_data" / "lesson_pack_chemical_reactions_hi.json"

# One entry per section: heading_hi, then one (r1, r2, extra_terms, glosses) per source paragraph.
# Glossary terms found in the source are attached automatically; extra_terms lists the terms a
# model would have to render without a glossary line (stored as unofficial, shown with a marker).
SECTIONS: list[tuple[str, list[tuple[str, str, list[tuple[str, str]], list[tuple[str, str]]]]]] = [
    (
        "परिचय",
        [
            (
                "अपने आस-पास देखिए। गर्म दिन में बाहर रखा दूध खट्टा हो जाता है। लोहे के गेट पर धीरे-धीरे भूरी, पपड़ीदार परत जम जाती है। चूल्हे पर खाना पकता है, और मोमबत्ती जलकर खत्म हो जाती है। इन सभी में एक नया पदार्थ बनता है, जिसके गुण पहले वाले पदार्थ से अलग होते हैं। ऐसा बदलाव, जिसमें एक या अधिक पदार्थ बदलकर नए पदार्थ बन जाते हैं, chemical reaction (रासायनिक अभिक्रिया) कहलाता है। जिन पदार्थों से हम शुरू करते हैं, उन्हें reactants (अभिकारक) कहते हैं, और जो नए पदार्थ बनते हैं, उन्हें products (उत्पाद) कहते हैं।",
                "Look around you. Milk left out on a warm day turns sour. An iron gate slowly gets a brown, flaky coating. Food cooks on the stove. A candle burns away to nothing. In each case a new substance is formed, and it has new properties. A change in which one or more substances turn into new substances is called a chemical reaction. The substances we start with are called reactants. The new substances formed are called products.",
                [],
                [("flaky coating", "पपड़ीदार परत"), ("substance", "पदार्थ"), ("properties", "गुण")],
            ),
            (
                "हमें कैसे पता चले कि chemical reaction (रासायनिक अभिक्रिया) हुई है? हम उसके संकेत देखते हैं। Chemical reaction में अवस्था बदल सकती है, रंग बदल सकता है, कोई gas (गैस) निकल सकती है, या temperature (ताप) बदल सकता है। जब magnesium की ribbon को हवा में जलाया जाता है, तो वह चौंधिया देने वाली सफेद लौ के साथ जलती है और सफेद पाउडर में बदल जाती है। यह पाउडर magnesium oxide है, जो magnesium के हवा में मौजूद oxygen से मिलने पर बनता है।",
                "How do we know that a chemical reaction has happened? We look for signs. A chemical reaction may show a change in state, a change in colour, a gas coming out, or a change in temperature. When a strip of magnesium ribbon is burnt in air, it burns with a very bright white flame. It changes into a white powder. The powder is magnesium oxide. It forms when magnesium combines with the oxygen in the air.",
                [],
                [("ribbon", "पट्टी"), ("flame", "लौ"), ("combines with", "के साथ मिलता है")],
            ),
        ],
    ),
    (
        "रासायनिक समीकरण (chemical equation) लिखना",
        [
            (
                "किसी अभिक्रिया को शब्दों में बताना लंबा हो जाता है। इसलिए रसायनज्ञ एक छोटा रूप लिखते हैं, जिसे chemical equation (रासायनिक समीकरण) कहते हैं। Magnesium के जलने का word-equation (शब्द-समीकरण) है: magnesium plus oxygen gives magnesium oxide, यानी magnesium और oxygen मिलकर magnesium oxide देते हैं। Reactants (अभिकारक) बाईं ओर लिखे जाते हैं और उनके बीच plus का चिह्न होता है। Products (उत्पाद) दाईं ओर लिखे जाते हैं। Products की ओर इशारा करता तीर अभिक्रिया की direction (दिशा) दिखाता है।",
                "Describing a reaction in words takes long. So chemists write a shorter form called a chemical equation. The word-equation for burning magnesium is: magnesium plus oxygen gives magnesium oxide. Reactants are written on the left side, with a plus sign between them. Products are written on the right side. An arrow points towards the products. It shows the direction of the reaction.",
                [],
                [("chemists", "रसायनज्ञ"), ("arrow", "तीर"), ("plus sign", "जोड़ का चिह्न")],
            ),
            (
                "नामों की जगह chemical formulae (रासायनिक सूत्र) इस्तेमाल करने से समीकरण और छोटा हो जाता है: Mg + O2 → MgO. तीर को \"gives\" यानी \"देता है\" पढ़ा जाता है। अब दोनों ओर के atoms (परमाणु) गिनिए। बाईं ओर oxygen के दो atoms हैं, पर दाईं ओर सिर्फ एक। यह समीकरण balanced नहीं है। Law of conservation of mass (द्रव्यमान संरक्षण का नियम) के अनुसार, chemical reaction (रासायनिक अभिक्रिया) में matter (द्रव्य) न तो बनाया जा सकता है और न ही नष्ट किया जा सकता है। Reactants (अभिकारक) का कुल mass (द्रव्यमान) products (उत्पाद) के कुल mass के बराबर होना चाहिए, इसलिए हर element (तत्व) के atoms की संख्या दोनों ओर समान होनी चाहिए।",
                "Using chemical formulae instead of names makes the equation even shorter: Mg + O2 → MgO. The arrow is read as \"gives\". Count the atoms on each side. There are two oxygen atoms on the left but only one on the right. So this equation is not balanced. The law of conservation of mass says that matter cannot be created or destroyed in a chemical reaction. The total mass of the reactants must be equal to the total mass of the products. So the number of atoms of each element must be the same on both sides.",
                [],
                [("balanced", "संतुलित"), ("created or destroyed", "बनाया या नष्ट किया"), ("equal to", "के बराबर")],
            ),
        ],
    ),
    (
        "रासायनिक समीकरण को संतुलित (balance) करना",
        [
            (
                "Magnesium के समीकरण को balance करने के लिए हम MgO के आगे coefficient (गुणांक) 2 लगाते हैं: Mg + O2 → 2MgO. अब दोनों ओर oxygen के दो-दो atoms (परमाणु) हैं, लेकिन दाईं ओर magnesium के दो atoms हैं और बाईं ओर सिर्फ एक। इसलिए हम Mg के आगे 2 लगाते हैं: 2Mg + O2 → 2MgO. अब समीकरण balanced है। याद रखिए, हम सूत्रों के आगे लिखे coefficients बदल सकते हैं, पर सूत्र के अंदर लिखे subscripts (पादांक) कभी नहीं बदल सकते, क्योंकि इससे पदार्थ ही बदल जाएगा।",
                "To balance the magnesium equation, we put a coefficient 2 before MgO. This gives Mg + O2 → 2MgO. Now there are two oxygen atoms on each side. But there are two magnesium atoms on the right and only one on the left. So we put a 2 before Mg: 2Mg + O2 → 2MgO. The equation is now balanced. Remember: we may change the coefficients in front of formulae. We must never change the subscripts inside a formula, because that would change the substance itself.",
                [("subscript", "पादांक")],
                [("subscripts", "सूत्र में नीचे लिखी छोटी संख्या"), ("substance", "पदार्थ"), ("in front of", "के आगे")],
            ),
            (
                "एक balanced equation (संतुलित समीकरण) में और जानकारी भी दी जा सकती है। Reactants (अभिकारक) और products (उत्पाद) की physical state (भौतिक अवस्था) इन संकेतों से दिखाई जाती है: (s) solid (ठोस), (l) liquid (द्रव), (g) gas (गैस), और (aq) aqueous solution (जलीय विलयन), जिसका अर्थ है पानी में बना solution (विलयन)। उदाहरण: Zn(s) + H2SO4(aq) → ZnSO4(aq) + H2(g). अभिक्रिया की शर्तें, जैसे temperature (ताप), pressure (दाब) या catalyst (उत्प्रेरक), तीर के ऊपर या नीचे लिखी जाती हैं।",
                "A balanced equation can carry more information. The physical states of the reactants and products are shown with symbols. (s) means solid, (l) means liquid, (g) means gas, and (aq) means an aqueous solution, which is a solution in water. For example: Zn(s) + H2SO4(aq) → ZnSO4(aq) + H2(g). Reaction conditions, such as temperature, pressure or a catalyst, are written above or below the arrow.",
                [],
                [("conditions", "शर्तें"), ("symbols", "संकेत"), ("carry more information", "और जानकारी देना")],
            ),
        ],
    ),
    (
        "रासायनिक अभिक्रियाओं के प्रकार",
        [
            (
                "Combination reaction (संयोजन अभिक्रिया) में दो या अधिक reactants (अभिकारक) मिलकर एक ही product (उत्पाद) बनाते हैं। जब calcium oxide, जिसे quick lime (बिना बुझा चूना) भी कहते हैं, पानी में डाला जाता है, तो वह तेज़ी से अभिक्रिया करके calcium hydroxide यानी slaked lime (बुझा हुआ चूना) बनाता है और बहुत सारी heat (ऊष्मा) छोड़ता है: CaO(s) + H2O(l) → Ca(OH)2(aq). Slaked lime के solution (विलयन) से दीवारों की सफेदी की जाती है। यह हवा की carbon dioxide से धीरे-धीरे अभिक्रिया करके दीवारों पर calcium carbonate की पतली, चमकदार परत बना देता है।",
                "In a combination reaction, two or more reactants join to form a single product. Calcium oxide is also called quick lime. When it is added to water, it reacts strongly to form calcium hydroxide, also called slaked lime, and gives out a lot of heat: CaO(s) + H2O(l) → Ca(OH)2(aq). A solution of slaked lime is used to whitewash walls. It slowly reacts with carbon dioxide in the air. This forms a thin, shiny layer of calcium carbonate on the walls.",
                [],
                [("reacts strongly", "तेज़ी से अभिक्रिया करता है"), ("whitewash", "सफेदी करना"), ("layer", "परत")],
            ),
            (
                "Decomposition reaction (वियोजन अभिक्रिया) इसका उल्टा है। इसमें एक ही reactant (अभिकारक) टूटकर दो या अधिक सरल products (उत्पाद) बनाता है। जब ferrous sulphate के crystals (क्रिस्टल) को गर्म किया जाता है, तो उनका हरा रंग चला जाता है और वे ferric oxide, sulphur dioxide और sulphur trioxide में टूट जाते हैं। जिस decomposition (वियोजन) के लिए heat (ऊष्मा) चाहिए, उसे thermal decomposition (ऊष्मीय वियोजन) कहते हैं। Decomposition बिजली से भी हो सकता है, जैसे electrolysis (विद्युत अपघटन) में पानी hydrogen और oxygen में टूटता है; और प्रकाश से भी, जैसे silver chloride धूप में स्लेटी हो जाता है। यही आखिरी अभिक्रिया black and white photography में इस्तेमाल होती है।",
                "A decomposition reaction is the opposite. One reactant breaks down into two or more simpler products. When ferrous sulphate crystals are heated, they lose their green colour. They break down into ferric oxide, sulphur dioxide and sulphur trioxide. Decomposition that needs heat is called thermal decomposition. Decomposition can also be caused by electricity. The electrolysis of water into hydrogen and oxygen is an example. It can also be caused by light, as when silver chloride turns grey in sunlight. This last reaction is used in black and white photography.",
                [],
                [("breaks down", "टूट जाता है"), ("simpler", "अधिक सरल"), ("sunlight", "धूप")],
            ),
            (
                "Displacement reaction (विस्थापन अभिक्रिया) में एक अधिक reactive (अभिक्रियाशील) element (तत्व) किसी कम reactive element को उसके compound (यौगिक) से हटा देता है। जब लोहे की कील को copper sulphate के नीले solution (विलयन) में रखा जाता है, तो कील भूरी हो जाती है और solution हल्का हरा हो जाता है: Fe(s) + CuSO4(aq) → FeSO4(aq) + Cu(s). Iron ने copper sulphate से copper को हटा दिया है, क्योंकि iron, copper से अधिक reactive है।",
                "In a displacement reaction, a more reactive element pushes out a less reactive element from its compound. Put an iron nail in a blue solution of copper sulphate. The nail becomes brownish, and the solution turns light green: Fe(s) + CuSO4(aq) → FeSO4(aq) + Cu(s). Iron has displaced copper from copper sulphate, because iron is more reactive than copper.",
                [],
                [("pushes out", "हटा देता है"), ("displaced", "हटा दिया, विस्थापित किया"), ("nail", "कील")],
            ),
            (
                "Double displacement reaction (द्विविस्थापन अभिक्रिया) में दो compounds (यौगिक) आपस में अपने ions (आयन) की अदला-बदली करके दो नए compounds बनाते हैं। जब sodium sulphate और barium chloride के solutions (विलयन) मिलाए जाते हैं, तो barium sulphate नाम का एक सफेद, insoluble (अविलेय) पदार्थ बनता है: Na2SO4(aq) + BaCl2(aq) → BaSO4(s) + 2NaCl(aq). Solution से अलग होकर नीचे बैठने वाले insoluble solid (ठोस) को precipitate (अवक्षेप) कहते हैं, और ऐसी अभिक्रिया को precipitation reaction (अवक्षेपण अभिक्रिया) भी कहते हैं।",
                "In a double displacement reaction, two compounds exchange their ions. This forms two new compounds. When solutions of sodium sulphate and barium chloride are mixed, a white insoluble substance called barium sulphate is formed: Na2SO4(aq) + BaCl2(aq) → BaSO4(s) + 2NaCl(aq). An insoluble solid that separates out of a solution is called a precipitate. Such a reaction is also called a precipitation reaction.",
                [],
                [("exchange", "अदला-बदली करना"), ("separates out", "अलग होकर नीचे बैठता है"), ("insoluble", "जो घुलता नहीं")],
            ),
        ],
    ),
    (
        "उपचयन (oxidation) और अपचयन (reduction)",
        [
            (
                "अगर अभिक्रिया के दौरान कोई पदार्थ oxygen पाता है या hydrogen खोता है, तो कहते हैं कि वह oxidised (उपचयित) हुआ है। अगर कोई पदार्थ oxygen खोता है या hydrogen पाता है, तो कहते हैं कि वह reduced (अपचयित) हुआ है। जब copper के पाउडर को गर्म किया जाता है, तो उस पर काले copper oxide की परत चढ़ जाती है, क्योंकि copper ने oxygen पा लिया है: 2Cu + O2 → 2CuO. अगर इस गर्म, काले copper oxide के ऊपर से hydrogen gas (गैस) गुज़ारी जाए, तो काली परत फिर से भूरी हो जाती है, क्योंकि copper oxide ने oxygen खो दिया है: CuO + H2 → Cu + H2O. यहाँ copper oxide reduced हुआ और hydrogen oxidised हुई। जिस अभिक्रिया में एक पदार्थ oxidised होता है और दूसरा reduced, उसे redox reaction (रेडॉक्स अभिक्रिया) कहते हैं।",
                "If a substance gains oxygen or loses hydrogen during a reaction, we say it is oxidised. If a substance loses oxygen or gains hydrogen, we say it is reduced. When copper powder is heated, it gets a coating of black copper oxide, because copper has gained oxygen: 2Cu + O2 → 2CuO. Now pass hydrogen gas over this hot black copper oxide. The black coating turns brown again, because copper oxide has lost oxygen: CuO + H2 → Cu + H2O. Here copper oxide is reduced and hydrogen is oxidised. A reaction in which one substance is oxidised while another is reduced is called a redox reaction.",
                [],
                [("gains", "पाता है"), ("loses", "खोता है"), ("coating", "परत")],
            ),
        ],
    ),
    (
        "दैनिक जीवन में उपचयन (oxidation) के प्रभाव",
        [
            (
                "Corrosion (संक्षारण) हवा, नमी या रसायनों के असर से किसी metal (धातु) का धीरे-धीरे खाए जाते जाना है। लोहे में rusting (जंग लगना) इसका सबसे जाना-पहचाना उदाहरण है: iron, oxygen और पानी से अभिक्रिया करके लाल-भूरी rust (जंग) बनाता है। Corrosion से कारों की body, पुल, रेलिंग और जहाज़ खराब होते हैं, और इस नुकसान की मरम्मत में बहुत खर्च आता है। Rusting रोकने के लिए paint करना, तेल लगाना और galvanising (यशदलेपन), यानी लोहे पर zinc की परत चढ़ाना, किया जाता है।",
                "Corrosion is the slow eating away of a metal by air, moisture or chemicals. The rusting of iron is the most common example. Iron reacts with oxygen and water to form reddish-brown rust. Corrosion damages car bodies, bridges, railings and ships. Repairing the damage costs a lot. Painting, oiling and galvanising are used to prevent rusting. Galvanising means coating iron with a layer of zinc.",
                [],
                [("eating away", "धीरे-धीरे खाए जाना"), ("moisture", "नमी"), ("prevent", "रोकना")],
            ),
            (
                "Rancidity (विकृतगंधिता) वसा और तेलों के oxidised (उपचयित) होने पर उनके स्वाद और गंध में आने वाला बदलाव है। खाद्य कंपनियाँ वसा वाले खाने में antioxidants (प्रतिऑक्सीकारक) नाम के पदार्थ मिलाती हैं, ताकि यह बदलाव धीमा हो। Chips के पैकेट में अक्सर nitrogen gas (गैस) भरी जाती है, ताकि chips का oxygen से संपर्क न हो। खाने को airtight डिब्बों में और refrigerator में रखने से भी oxidation (उपचयन) धीमा हो जाता है।",
                "Rancidity is the change in the taste and smell of fats and oils when they are oxidised. Food companies add substances called antioxidants to fatty foods to slow down this change. Chips packets are often filled with nitrogen gas, so that the chips do not touch oxygen. Keeping food in airtight containers and in a refrigerator also slows down oxidation.",
                [],
                [("fats", "वसा"), ("airtight", "हवाबंद"), ("touch", "संपर्क में आना")],
            ),
        ],
    ),
]


def item(section: str, concept: str, pids: list[str], depends_on: str, en: tuple, hi: tuple, sibling: tuple) -> tuple[str, ItemOut]:
    """en = (stem, options, answer_index, explanation); hi = (stem, options, explanation); sibling like en."""
    return section, ItemOut(
        concept=concept, paragraph_ids=pids, depends_on=depends_on,
        stem_en=en[0], options_en=en[1], answer_index=en[2], explanation_en=en[3],
        stem_hi=hi[0], options_hi=hi[1], explanation_hi=hi[2],
        sibling_stem_en=sibling[0], sibling_options_en=sibling[1], sibling_answer_index=sibling[2], sibling_explanation_en=sibling[3],
    )


# Hand-written check items: an English item, its Hindi twin (same options, same key) and a sibling.
ITEMS = [
    item("S1", "signs of a chemical reaction", ["P2"], "P1",
         ("Which of these is NOT a sign that a chemical reaction has taken place?",
          ["A change in colour", "The evolution of a gas", "A change in temperature", "A change in the position of the container"], 3,
          "Colour, gas and temperature changes are the signs the chapter lists; moving the container changes nothing in the substances."),
         ("इनमें से कौन-सा chemical reaction (रासायनिक अभिक्रिया) होने का संकेत नहीं है?",
          ["रंग में बदलाव", "गैस का निकलना", "ताप में बदलाव", "बर्तन की जगह में बदलाव"],
          "रंग, गैस और ताप में बदलाव अध्याय में दिए संकेत हैं; बर्तन हिलाने से पदार्थ नहीं बदलते।"),
         ("When magnesium ribbon is burnt in air, which sign of a chemical reaction is seen?",
          ["A white powder forms with a dazzling white flame", "The ribbon becomes longer", "The ribbon melts and then freezes back", "Nothing visible happens"], 0,
          "Magnesium burns with a dazzling white flame and turns into white magnesium oxide, a new substance with new properties.")),
    item("S2", "reactants and products", ["P3"], "P1",
         ("In the word-equation 'magnesium plus oxygen gives magnesium oxide', which substances are the reactants?",
          ["Magnesium and oxygen", "Magnesium oxide only", "Oxygen and magnesium oxide", "Magnesium only"], 0,
          "Reactants are the substances we start with, written on the left of the arrow."),
         ("शब्द-समीकरण 'magnesium plus oxygen gives magnesium oxide' में reactants (अभिकारक) कौन-से पदार्थ हैं?",
          ["Magnesium और oxygen", "सिर्फ magnesium oxide", "Oxygen और magnesium oxide", "सिर्फ magnesium"],
          "Reactants वे पदार्थ हैं जिनसे हम शुरू करते हैं; वे तीर के बाईं ओर लिखे जाते हैं।"),
         ("In a chemical equation, on which side of the arrow are the products written?",
          ["On the left-hand side", "On the right-hand side", "Above the arrow", "Below the arrow"], 1,
          "Products are written on the right-hand side; the arrow points towards them.")),
    item("S2", "law of conservation of mass", ["P4"], "P3",
         ("Why must the number of atoms of each element be the same on both sides of a chemical equation?",
          ["Because reactants are always heavier than products", "Because matter can neither be created nor destroyed in a chemical reaction", "Because the arrow must point to the right", "Because gases escape during a reaction"], 1,
          "By the law of conservation of mass the total mass of reactants equals the total mass of products, so atoms are neither created nor destroyed."),
         ("किसी chemical equation (रासायनिक समीकरण) में हर element (तत्व) के atoms की संख्या दोनों ओर बराबर क्यों होनी चाहिए?",
          ["क्योंकि reactants हमेशा products से भारी होते हैं", "क्योंकि chemical reaction में matter न बनाया जा सकता है, न नष्ट किया जा सकता है", "क्योंकि तीर दाईं ओर होना चाहिए", "क्योंकि अभिक्रिया में गैस बाहर निकल जाती है"],
          "द्रव्यमान संरक्षण का नियम: reactants का कुल mass products के कुल mass के बराबर होता है, इसलिए atoms न बनते हैं, न नष्ट होते हैं।"),
         ("What makes Mg + O2 → MgO an unbalanced equation?",
          ["Two oxygen atoms on the left but only one on the right", "Two magnesium atoms on the left but only one on the right", "Oxygen is written as O2 instead of O", "The arrow points the wrong way"], 0,
          "Count the atoms: oxygen is 2 on the left and 1 on the right, so the equation is not balanced.")),
    item("S3", "balancing with coefficients", ["P5"], "P4",
         ("To balance Mg + O2 → MgO, what may we change?",
          ["The subscript in O2", "The coefficients in front of the formulae", "The formula MgO to MgO2", "The arrow to an equals sign"], 1,
          "Coefficients in front of formulae may be changed; subscripts inside a formula never, because that would change the substance."),
         ("Mg + O2 → MgO को balance करने के लिए हम क्या बदल सकते हैं?",
          ["O2 में subscript", "सूत्रों के आगे लिखे coefficients (गुणांक)", "सूत्र MgO को MgO2", "तीर को बराबर के चिह्न में"],
          "सूत्रों के आगे लिखे coefficients बदले जा सकते हैं; सूत्र के अंदर के subscripts कभी नहीं, क्योंकि उससे पदार्थ ही बदल जाता है।"),
         ("Which is the balanced form of the magnesium equation?",
          ["Mg + O2 → MgO", "Mg + O2 → 2MgO", "2Mg + O2 → 2MgO", "2Mg + 2O2 → MgO"], 2,
          "2Mg + O2 → 2MgO has two Mg and two O atoms on each side.")),
    item("S3", "state symbols", ["P6"], "P5",
         ("In Zn(s) + H2SO4(aq) → ZnSO4(aq) + H2(g), what does (aq) mean?",
          ["A solid", "A gas", "A solution in water", "A liquid metal"], 2,
          "(aq) stands for aqueous solution, a solution in water."),
         ("Zn(s) + H2SO4(aq) → ZnSO4(aq) + H2(g) में (aq) का क्या अर्थ है?",
          ["ठोस", "गैस", "पानी में बना solution (विलयन)", "द्रव धातु"],
          "(aq) का अर्थ aqueous solution (जलीय विलयन) है, यानी पानी में बना घोल।"),
         ("Where are reaction conditions such as temperature or a catalyst written in an equation?",
          ["Above or below the arrow", "Before the reactants", "After the products", "Inside the brackets"], 0,
          "Conditions are written above or below the arrow.")),
    item("S4", "types of reactions", ["P7", "P8", "P9", "P10"], "P3",
         ("Fe(s) + CuSO4(aq) → FeSO4(aq) + Cu(s) is an example of which type of reaction?",
          ["Combination reaction", "Decomposition reaction", "Displacement reaction", "Double displacement reaction"], 2,
          "Iron, the more reactive element, displaces copper from its compound."),
         ("Fe(s) + CuSO4(aq) → FeSO4(aq) + Cu(s) किस प्रकार की अभिक्रिया का उदाहरण है?",
          ["Combination reaction (संयोजन अभिक्रिया)", "Decomposition reaction (वियोजन अभिक्रिया)", "Displacement reaction (विस्थापन अभिक्रिया)", "Double displacement reaction (द्विविस्थापन अभिक्रिया)"],
          "अधिक reactive element iron, copper को उसके compound से हटा देता है।"),
         ("CaO(s) + H2O(l) → Ca(OH)2(aq) is a combination reaction because:",
          ["Two reactants form a single product", "One reactant breaks into two products", "Two compounds exchange ions", "A gas is released"], 0,
          "Calcium oxide and water combine to form one product, calcium hydroxide.")),
    item("S4", "precipitation", ["P10"], "P9",
         ("When sodium sulphate and barium chloride solutions are mixed, the white insoluble barium sulphate that forms is called a:",
          ["Catalyst", "Precipitate", "Reactant", "Solvent"], 1,
          "An insoluble solid that separates out of a solution is a precipitate."),
         ("जब sodium sulphate और barium chloride के solutions मिलाए जाते हैं, तो जो सफेद insoluble barium sulphate बनता है, उसे क्या कहते हैं?",
          ["Catalyst (उत्प्रेरक)", "Precipitate (अवक्षेप)", "Reactant (अभिकारक)", "Solvent (विलायक)"],
          "Solution से अलग होकर नीचे बैठने वाला insoluble ठोस precipitate कहलाता है।"),
         ("In a double displacement reaction, what do the two compounds exchange?",
          ["Their ions", "Their colours", "Their physical states", "Their coefficients"], 0,
          "Two compounds exchange their ions to form two new compounds.")),
    item("S5", "oxidation and reduction", ["P11"], "P1",
         ("In CuO + H2 → Cu + H2O, which substance is oxidised?",
          ["CuO", "H2", "Cu", "H2O"], 1,
          "Hydrogen gains oxygen to form H2O, so it is oxidised; copper oxide loses oxygen, so it is reduced."),
         ("CuO + H2 → Cu + H2O में कौन-सा पदार्थ oxidised (उपचयित) हो रहा है?",
          ["CuO", "H2", "Cu", "H2O"],
          "Hydrogen ने oxygen पाकर H2O बनाया, इसलिए वह oxidised हुई; copper oxide ने oxygen खोया, इसलिए वह reduced हुआ।"),
         ("A reaction in which one substance is oxidised while another is reduced is called a:",
          ["Combination reaction", "Redox reaction", "Precipitation reaction", "Thermal decomposition"], 1,
          "Oxidation and reduction happening together make a redox reaction.")),
    item("S6", "corrosion and rancidity", ["P12", "P13"], "P11",
         ("Why are chips packets flushed with nitrogen gas?",
          ["To make the chips crisper", "So that the chips are not in contact with oxygen", "To add flavour", "To make the packet lighter"], 1,
          "Rancidity is caused by the oxidation of fats and oils; keeping oxygen away slows it."),
         ("Chips के पैकेट में nitrogen gas (गैस) क्यों भरी जाती है?",
          ["ताकि chips और कुरकुरे हों", "ताकि chips का oxygen से संपर्क न हो", "स्वाद बढ़ाने के लिए", "पैकेट हल्का करने के लिए"],
          "Rancidity वसा और तेलों के oxidation से होती है; oxygen को दूर रखने से वह धीमी हो जाती है।"),
         ("Galvanising protects iron from rusting by:",
          ["Coating it with a layer of zinc", "Heating it in air", "Keeping it in water", "Adding antioxidants to it"], 0,
          "Galvanising means coating iron with a layer of zinc, which keeps air and moisture away.")),
]


def build() -> LessonPack:
    glossary = Glossary.load(language="hi")
    text = SOURCE.read_text(encoding="utf-8")
    sections = build_sections(text)
    assert len(sections) == len(SECTIONS), f"segmenter gave {len(sections)} sections, pack has {len(SECTIONS)}"
    for sec, (heading_hi, paras) in zip(sections, SECTIONS):
        assert len(sec.paragraphs) == len(paras), f"{sec.id}: {len(sec.paragraphs)} source vs {len(paras)} authored paragraphs"
        sec.heading_hi = heading_hi
        sec.status = "ready"
        for p, (r1, r2, extra_terms, glosses) in zip(sec.paragraphs, paras):
            spans = spans_of(p)
            failures = check_paragraph(p.source, masked_source(p), spans, apply_spans(r1, spans), apply_spans(r2, spans), glossary)
            assert not failures, f"{p.id}: {failures}"
            terms = [TermUse(en=t.en, hi=t.hi, official=True) for t in glossary.terms_in(p.source)]
            terms += [TermUse(en=en, hi=hi, official=False) for en, hi in extra_terms]
            p.r1, p.r2 = r1, r2
            p.terms = terms
            p.glosses = [Gloss(word=w, hi=h) for w, h in glosses]
            for g in p.glosses:
                assert g.word in r2, f"{p.id}: gloss word {g.word!r} not in r2"
            p.checks = Checks(status="ok", attempts=1)
    pack = LessonPack(
        id="sample-chem-hi",
        title="Chemical Reactions and Equations",
        language="hi",
        status="ready",
        stage="done",
        progress=["segment", "adapt", "review", "items", "answerability"],
        created_at="2026-12-18T00:00:00+00:00",
        source_text=text,
        source_chars=len(text),
        sections=sections,
        model="reference",
        review_model="reference",
        provider="reference",
        usage=Usage(),
        is_sample=True,
    )
    order = [p.id for p in pack.paragraphs()]
    by_id = {sec.id: sec for sec in sections}
    for n, (section_id, out) in enumerate(ITEMS, start=1):
        built = build_item(out, by_id[section_id], order, n)
        built.answerability = "skipped"  # hand-written; the second-model check is for generated items
        assert not built.problems, f"item {n}: {built.problems}"
        pack.items.append(built)
    pack.glossary = merge_terms(pack)
    pack.stats = compute_stats(pack)
    return pack


if __name__ == "__main__":
    pack = build()
    OUT.write_text(json.dumps(pack.model_dump(), ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"wrote {OUT.name} ({OUT.stat().st_size // 1024} KB, {len(pack.sections)} sections, {pack.stats.paragraphs} paragraphs, {len(pack.items)} items, {len(pack.glossary)} terms, {pack.stats.unofficial_terms} unofficial)")
