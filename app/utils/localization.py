# app/utils/localization.py
import re
import logging
from typing import Dict, Any, List, Union

logger = logging.getLogger(__name__)

# Complete translation mapping database
WEATHER_TRANSLATIONS = {
    "gu": {
        # Conditions
        "sunny": "તડકો",
        "clear": "સાફ આકાશ",
        "partly cloudy": "આંશિક વાદળછાયું",
        "cloudy": "વાદળછાયું",
        "overcast": "વાદળછાયું",
        "mist": "ધુમ્મસ",
        "patchy rain nearby": "નજીકમાં વરસાદી વાતાવરણ",
        "patchy snow nearby": "નજીકમાં બરફવર્ષા",
        "patchy sleet nearby": "નજીકમાં કરાવાળો વરસાદ",
        "patchy freezing drizzle nearby": "નજીકમાં ઠંડુ ટીપું પડવું",
        "thundery outbreaks possible": "ગાજવીજની શક્યતા",
        "blowing snow": "પવન સાથે બરફવર્ષા",
        "blizzard": "બરફનું વાવાઝોડું",
        "fog": "ધુમ્મસ",
        "freezing fog": "ઠંડુ ધુમ્મસ",
        "patchy light drizzle": "છૂટોછવાયો હળવો ઝરમર વરસાદ",
        "light drizzle": "ઝરમર વરસાદ",
        "freezing drizzle": "ઠંડો ઝરમર વરસાદ",
        "heavy freezing drizzle": "ભારે ઠંડો ઝરમર વરસાદ",
        "patchy light rain": "છૂટોછવાયો હળવો વરસાદ",
        "light rain": "હળવો વરસાદ",
        "moderate rain at times": "વખતોવખત મધ્યમ વરસાદ",
        "moderate rain": "મધ્યમ વરસાદ",
        "heavy rain at times": "વખતોવખત ભારે વરસાદ",
        "heavy rain": "ભારે વરસાદ",
        "light freezing rain": "હળવો ઠંડો વરસાદ",
        "moderate or heavy freezing rain": "મધ્યમ અથવા ભારે ઠંડો વરસાદ",
        "light sleet": "હળવો કરાવાળો વરસાદ",
        "moderate or heavy sleet": "મધ્યમ અથવા ભારે કરાવાળો વરસાદ",
        "patchy light snow": "છૂટોછવાયો હળવો બરફવર્ષા",
        "light snow": "હળવો બરફવર્ષા",
        "patchy moderate snow": "છૂટોછવાયો મધ્યમ બરફવર્ષા",
        "moderate snow": "મધ્યમ બરફવર્ષા",
        "patchy heavy snow": "છૂટોછવાયો ભારે બરફવર્ષા",
        "heavy snow": "ભારે બરફવર્ષા",
        "ice pellets": "કરા",
        "light rain shower": "વરસાદનું હળવું ઝાપટું",
        "moderate or heavy rain shower": "મધ્યમ કે ભારે વરસાદનું ઝાપટું",
        "torrential rain shower": "મુશળધાર વરસાદનું ઝાપટું",
        "light sleet showers": "હળવા કરાવાળો વરસાદના ઝાપટાં",
        "moderate or heavy sleet showers": "મધ્યમ કે ભારે કરાવાળો વરસાદના ઝાપટાં",
        "light snow showers": "હળવો બરફવર્ષાનો ઝાપટો",
        "moderate or heavy snow showers": "મધ્યમ કે ભારે બરફવર્ષાના ઝાપટાં",
        "light showers of ice pellets": "હળવા કરાના ઝાપટાં",
        "moderate or heavy showers of ice pellets": "મધ્યમ કે ભારે કરાના ઝાપટાં",
        "patchy light rain with thunder": "વીજળીના ગડગડાટ સાથે છૂટોછવાયો હળવો વરસાદ",
        "moderate or heavy rain with thunder": "વીજળીના ગડગડાટ સાથે મધ્યમ કે ભારે વરસાદ",
        "patchy light snow with thunder": "વીજળીના ગડગડાટ સાથે છૂટોછવાયો હળવો બરફવર્ષા",
        "moderate or heavy snow with thunder": "વીજળીના ગડગડાટ સાથે મધ્યમ કે ભારે બરફવર્ષા",
        "sunny weather": "ખુશનુમા તડકો",
        "unknown": "અજ્ઞાત",

        # Alert/Advisory Titles
        "heavy rain alert": "ભારે વરસાદની ચેતવણી",
        "heavy rain warning": "ભારે વરસાદની ચેતવણી",
        "moderate rain warning": "મધ્યમ વરસાદની ચેતવણી",
        "thunderstorm warning": "વાવાઝોડાની ચેતવણી",
        "thunderstorm alert": "વાવાઝોડાની ચેતવણી",
        "strong wind alert": "તેજ પવનની ચેતવણી",
        "strong wind warning": "તેજ પવનની ચેતવણી",
        "extreme heat wave warning": "અતિશય ગરમી (લૂ) ની ચેતવણી",
        "extreme heatwave warning": "અતિશય ગરમી (લૂ) ની ચેતવણી",
        "cold wave warning": "કોલ્ડ વેવ (અતિશય ઠંડી) ની ચેતવણી",
        "critical frost warning": "અતિશય ઝાકળ/બરફની ચેતવણી",
        "fog & mist alert": "ધુમ્મસની ચેતવણી",
        "high uv index warning": "ઉચ્ચ યુવી ઇન્ડેક્સ ચેતવણી",
        "high uv warning": "ઉચ્ચ યુવી ઇન્ડેક્સ ચેતવણી",
        "high humidity alert": "વધુ ભેજની ચેતવણી",
        "low humidity alert": "ઓછા ભેજની ચેતવણી",
        "hailstorm alert": "કરા સાથે વરસાદની ચેતવણી",
        "delay irrigation": "સિંચાઈ મોડી કરો",
        "postpone liquid application": "છંટકાવ મુલતવી રાખો",
        "avoid pesticide spraying": "કીટનાશક છંટકાવ ટાળો",
        "irrigate in early morning": "વહેલી સવારે સિંચાઈ કરો",
        "maintain soil evaporation barrier": "જમીનમાં ભેજ જાળવો",
        "disease precaution": "રોગ નિયંત્રણની તૈયારી કરો",
        "safe farming day": "ખેતી માટે સારો દિવસ",
        "farming advisory": "કૃષિ સલાહ",
        
        # Risk Levels
        "very low": "ખૂબ જ ઓછું",
        "low": "ઓછું",
        "medium": "મધ્યમ",
        "high": "વધારે",
        "critical": "ખૂબ જ ગંભીર",
        
        # Crop advisories
        "heavy rain: delay spraying and sowing": "ભારે વરસાદ: છંટકાવ અને વાવણી મુલતવી રાખો",
        "strong wind: provide support": "તેજ પવન: ટેકો આપો",
        "high humidity: boll rot risk": "વધુ ભેજ: બોલ રોટ (રોગ) નું જોખમ",
        "rain looming: delay irrigation": "વરસાદની શક્યતા: સિંચાઈ મોડી કરો",
        "high humidity: tikka leaf spot risk": "વધુ ભેજ: ટીક્કા લીફ સ્પોટનું જોખમ",
        "heat stress: light irrigation required": "ગરમીનું જોખમ: હળવી સિંચાઈની જરૂરિયાત",
        "heavy rain: favorable for transplanting": "ભારે વરસાદ: રોપણી માટે અનુકૂળ સમય",
        "dry spell: maintain water level": "સૂકો સમય: પાણીનું સ્તર જાળવો",
        "cold conditions: seedling protection": "ઠંડુ વાતાવરણ: ધરુનું રક્ષણ કરો",
        "cool weather: excellent for tillering": "ઠંડુ વાતાવરણ: કલ્લી ફૂટવા માટે ઉત્તમ સમય",
        "frost alert: protect wheat crop": "ઝાકળ/બરફ ચેતવણી: ઘઉંના પાકનું રક્ષણ કરો",
        "terminal heat warning": "ગરમીની ચેતવણી (ટર્મિનલ હીટ)",
        "rain at flowering: ergot risk": "ફૂલ આવવાના સમયે વરસાદ: અર્ગટ (રોગ) નું જોખમ",
        "high heat: early irrigation recommended": "વધુ ગરમી: વહેલી સવારે સિંચાઈ કરવાની ભલામણ",
        "high wind: lodging risk": "તેજ પવન: પાક પડી જવાનું જોખમ",

        # General static segments
        "no rain expected in the next 7 days": "આગામી ૭ દિવસમાં કોઈ વરસાદની શક્યતા નથી",
        "good morning.": "શુભ સવાર.",
        "light rain showers are possible during the day.": "દિવન દરમિયાન હળવા વરસાદના ઝાપટાં પડવાની શક્યતા છે.",
        "no significant rain is expected today.": "આજે કોઈ ખાસ વરસાદની સંભાવના નથી.",
        "avoid pesticide spraying today due to high wind speed.": "પવનની તેજ ગતિને લીધે આજે જંતુનાશકોનો છંટકાવ કરવાનું ટાળો.",
        "avoid liquid chemical spraying to prevent product runoff.": "દવાના ધોવાણને રોકવા માટે આજે પ્રવાહી કેમિકલનો છંટકાવ કરવાનું ટાળો.",
        "halt irrigation activities and let natural rainfall water fields.": "સિંચાઈની પ્રવૃત્તિઓ બંધ રાખો અને પાકને કુદરતી વરસાદથી પાણી મળવા દો.",
        "morning is suitable for irrigation.": "સિંચાઈ માટે સવારનો સમય અનુકૂળ છે.",
        "evening is recommended for irrigation to avoid evaporation.": "બાષ્પીભવન અટકાવવા સાંજે પિયત આપવાની ભલામણ છે.",
        "monitor crops for potential fungal infections due to high humidity.": "હવામાં વધુ ભેજને લીધે સંભવિત ફૂગના ચેપ માટે પાક પર નજર રાખો.",
        "frost danger detected. provide light evening irrigation to raise soil temperature.": "ઝાકળ/બરફનું જોખમ છે. જમીનનું તાપમાન વધારવા સાંજે હળવી સિંચાઈ કરો."
    },
    "hi": {
        # Conditions
        "sunny": "धूप",
        "clear": "साफ",
        "partly cloudy": "आंशिक रूप से बादल छाए रहना",
        "cloudy": "बादल छाए रहना",
        "overcast": "घने बादल",
        "mist": "धुंध",
        "patchy rain nearby": "आसपास छिटपुट बारिश",
        "thundery outbreaks possible": "आंधी-तूफान की संभावना",
        "fog": "कोहरा",
        "freezing fog": "जमने वाला कोहरा",
        "light drizzle": "बूंदाबांदी",
        "patchy light rain": "रिमझिम बारिश",
        "light rain": "हल्की बारिश",
        "moderate rain": "मध्यम बारिश",
        "heavy rain": "भारी बारिश",
        "light rain shower": "हल्की बौछार",
        "moderate or heavy rain shower": "मध्यम या भारी बौछार",
        "torrential rain shower": "मूसलाधार बारिश",
        "patchy light rain with thunder": "गरज के साथ हल्की बारिश",
        "moderate or heavy rain with thunder": "गरज के साथ मध्यम या भारी बारिश",
        "sunny weather": "धूप वाला मौसम",
        "unknown": "अज्ञात",

        # Alert/Advisory Titles
        "heavy rain alert": "भारी बारिश की चेतावनी",
        "heavy rain warning": "भारी बारिश की चेतावनी",
        "moderate rain warning": "मध्यम बारिश की चेतावनी",
        "thunderstorm warning": "आंधी-तूफान की चेतावनी",
        "thunderstorm alert": "आंधी-तूफान की चेतावनी",
        "strong wind alert": "तेज हवा की चेतावनी",
        "strong wind warning": "तेज हवा की चेतावनी",
        "extreme heat wave warning": "अत्यधिक लू की चेतावनी",
        "extreme heatwave warning": "अत्यधिक लू की चेतावनी",
        "cold wave warning": "शीत लहर की चेतावनी",
        "critical frost warning": "अत्यधिक पाले की चेतावनी",
        "fog & mist alert": "कोहरे और धुंध की चेतावनी",
        "high uv index warning": "उच्च यूवी सूचकांक चेतावनी",
        "high uv warning": "उच्च यूवी सूचकांक चेतावनी",
        "high humidity alert": "अत्यधिक आर्द्रता की चेतावनी",
        "low humidity alert": "कम आर्द्रता की चेतावनी",
        "hailstorm alert": "ओलावृष्टि की चेतावनी",
        "delay irrigation": "सिंचाई स्थगित करें",
        "postpone liquid application": "छिड़काव स्थगित करें",
        "avoid pesticide spraying": "कीटनाशक छिड़काव से बचें",
        "irrigate in early morning": "सुबह जल्दी सिंचाई करें",
        "maintain soil evaporation barrier": "मिट्टी में नमी बनाए रखें",
        "disease precaution": "रोग की रोकथाम",
        "safe farming day": "खेती के लिए सुरक्षित दिन",
        "farming advisory": "कृषि सलाह",
        
        # Risk Levels
        "very low": "बहुत कम",
        "low": "कम",
        "medium": "मध्यम",
        "high": "उच्च",
        "critical": "गंभीर",

        # Crop advisories
        "heavy rain: delay spraying and sowing": "भारी बारिश: छिड़काव और बुवाई स्थगित करें",
        "strong wind: provide support": "तेज हवा: सहारा प्रदान करें",
        "high humidity: boll rot risk": "उच्च आर्द्रता: बॉल रॉट का खतरा",
        "rain looming: delay irrigation": "बारिश की संभावना: सिंचाई स्थगित करें",
        "high humidity: tikka leaf spot risk": "उच्च आर्द्रता: टिक्का रोग का खतरा",
        "heat stress: light irrigation required": "गर्मी का तनाव: हल्की सिंचाई की आवश्यकता",
        "heavy rain: favorable for transplanting": "भारी बारिश: रोपाई के लिए अनुकूल समय",
        "dry spell: maintain water level": "सूखा दौर: जल स्तर बनाए रखें",
        "cold conditions: seedling protection": "ठंडी स्थिति: पौधों की सुरक्षा करें",
        "cool weather: excellent for tillering": "ठंडा मौसम: कल्ले फूटने के लिए उत्कृष्ट",
        "frost alert: protect wheat crop": "पाला चेतावनी: गेहूं की फसल की रक्षा करें",
        "terminal heat warning": "गर्मी की चेतावनी (टर्मिनल हीट)",
        "rain at flowering: ergot risk": "फूल आने पर बारिश: अरगट रोग का खतरा",
        "high heat: early irrigation recommended": "उच्च गर्मी: सुबह जल्दी सिंचाई की सलाह",
        "high wind: lodging risk": "तेज हवा: फसल गिरने का खतरा",

        # General static segments
        "no rain expected in the next 7 days": "अगले ७ दिनों में कोई बारिश की संभावना नहीं है",
        "good morning.": "सुप्रभात।",
        "light rain showers are possible during the day.": "दिन के दौरान हल्की बौछारें पड़ने की संभावना है।",
        "no significant rain is expected today.": "आज कोई महत्वपूर्ण बारिश की उम्मीद नहीं है।",
        "avoid pesticide spraying today due to high wind speed.": "हवा की तेज गति के कारण आज कीटनाशकों के छिड़काव से बचें।",
        "avoid liquid chemical spraying to prevent product runoff.": "उत्पाद के बहने से रोकने के लिए आज तरल रासायनिक छिड़काव से बचें।",
        "halt irrigation activities and let natural rainfall water fields.": "सिंचाई गतिविधियाँ रोकें और प्राकृतिक वर्षा से खेतों को पानी मिलने दें।",
        "morning is suitable for irrigation.": "सिंचाई के लिए सुबह का समय उपयुक्त है।",
        "evening is recommended for irrigation to avoid evaporation.": "वाष्पीकरण से बचने के लिए शाम को सिंचाई करने की सलाह दी जाती है।",
        "monitor crops for potential fungal infections due to high humidity.": "उच्च आर्द्रता के कारण संभावित कवक संक्रमण के लिए फसलों की निगरानी करें।",
        "frost danger detected. provide light evening irrigation to raise soil temperature.": "पाले का खतरा। मिट्टी का तापमान बढ़ाने के लिए शाम को हल्की सिंचाई करें।"
    }
}

def _translate_period_gu(period: str) -> str:
    p = period.lower()
    if "morning" in p: return "સવાર"
    if "afternoon" in p: return "બપોર"
    if "evening" in p: return "સાંજ"
    return "રાત્રિ"

def _translate_period_hi(period: str) -> str:
    p = period.lower()
    if "morning" in p: return "सुबह"
    if "afternoon" in p: return "दोपहर"
    if "evening" in p: return "शाम"
    return "रात"

# Regex pattern lists with translations
DYNAMIC_PATTERNS = {
    "gu": [
        (re.compile(r"Expected on ([\d-]+) during the (\w+)", re.I),
         lambda m: f"{m.group(1)} ના રોજ {_translate_period_gu(m.group(2))} દરમિયાન અપેક્ષિત"),
         
        (re.compile(r"heavy rain is expected with a (\d+)% probability\.", re.I),
         lambda m: f"ભારે વરસાદની {m.group(1)}% શક્યતા છે."),
         
        (re.compile(r"moderate rain is expected with a (\d+)% chance\.", re.I),
         lambda m: f"મધ્યમ વરસાદની {m.group(1)}% શક્યતા છે."),
         
        (re.compile(r"thunderstorms are forecasted with status: '(.+)'\.", re.I),
         lambda m: f"વાવાઝોડા અને વીજળીની શક્યતા છે: '{translate_weather_text(m.group(1), 'gu')}'."),
         
        (re.compile(r"strong winds up to ([\d\.]+) kph are expected\.", re.I),
         lambda m: f"આશરે {m.group(1)} કિમી પ્રતિ કલાકની ઝડપે તેજ પવન ફૂંકાવાની શક્યતા છે."),
         
        (re.compile(r"extreme temperatures reaching ([\d\.]+)°c are forecasted\.", re.I),
         lambda m: f"અતિશય તાપમાન {m.group(1)}°C સુધી પહોંચવાની શક્યતા છે."),
         
        (re.compile(r"temperatures expected to drop to ([\d\.]+)°c\.", re.I),
         lambda m: f"તાપમાન ઘટીને {m.group(1)}°C સુધી પહોંચવાની સંભાવના છે."),
         
        (re.compile(r"near freezing temperatures reaching ([\d\.]+)°c are expected, which causes frost damage\.", re.I),
         lambda m: f"ઠંડીનું પ્રમાણ વધતાં તાપમાન {m.group(1)}°C સુધી પહોંચવાની સંભાવના છે, જેનાથી પાકને નુકસાન થઈ શકે છે."),
         
        (re.compile(r"high solar uv index of ([\d\.]+) is forecasted\.", re.I),
         lambda m: f"યુવી ઇન્ડેક્સ {m.group(1)} ની ઊંચી સપાટી જોવા મળી શકે છે."),
         
        (re.compile(r"relative humidity levels are high at (\d+)%\.", re.I),
         lambda m: f"હવામાં ભેજનું પ્રમાણ {m.group(1)}% જેટલું વધારે છે."),
         
        (re.compile(r"relative humidity levels are low at (\d+)%\.", re.I),
         lambda m: f"હવામાં ભેજનું પ્રમાણ {m.group(1)}% જેટલું ઓછું છે."),
         
        (re.compile(r"hail is predicted with status '(.+)' on ([\d-]+)\.", re.I),
         lambda m: f"તારીખ {m.group(2)} પર કરા પડવાની શક્યતા છે: '{translate_weather_text(m.group(1), 'gu')}'."),
         
        # General advisories
        (re.compile(r"heavy rain \((\d+)%\) is forecasted, which saturates soil natural fields\.", re.I),
         lambda m: f"ભારે વરસાદની ({m.group(1)}%) સંભાવના છે, જે જમીનને વધુ ભીની કરશે."),
         
        (re.compile(r"moderate rain \((\d+)%\) predicted\.", re.I),
         lambda m: f"મધ્યમ વરસાદની ({m.group(1)}%) સંભાવના છે."),
         
        (re.compile(r"winds up to ([\d\.]+) kph are predicted\.", re.I),
         lambda m: f"{m.group(1)} કિમી પ્રતિ કલાકની ઝડપે પવન ફૂંકાવાની શક્યતા છે."),
         
        (re.compile(r"uv index is high \(([\d\.]+)\), causing severe water evaporation\.", re.I),
         lambda m: f"યુવી ઇન્ડેક્સ વધુ ({m.group(1)}) હોવાથી ભેજ ઝડપથી સુકાઈ જશે."),
         
        (re.compile(r"high temperature \(([\d\.]+)°c\) increases crop water requirement\.", re.I),
         lambda m: f"ઊંચું તાપમાન ({m.group(1)}°C) પાકની પાણીની જરૂરિયાત વધારે છે."),
         
        (re.compile(r"cold temperature \(([\d\.]+)°c\) could lead to frost formation\.", re.I),
         lambda m: f"નીચું તાપમાન ({m.group(1)}°C) બરફ/ઝાકળ જમાવી શકે છે."),
         
        (re.compile(r"high humidity \((\d+)%\) creates favorable conditions for fungal diseases\.", re.I),
         lambda m: f"હવામાં વધુ ભેજ ({m.group(1)}%) ફૂગના રોગો માટે અનુકૂળ વાતાવરણ બનાવે છે."),

        # Crop advisories description/recommendation mapping
        (re.compile(r"heavy rain \((\d+)%\) predicted on ([\d-]+) will wash away chemicals and waterlog soil\.", re.I),
         lambda m: f"તારીખ {m.group(2)} ના રોજ અપેક્ષિત ભારે વરસાદ ({m.group(1)}%) દવાઓ ધોઈ નાખશે અને જમીનમાં પાણી ભરાઈ જશે."),
         
        (re.compile(r"strong winds of ([\d\.]+) kph may cause lodging of tall cotton stalks\.", re.I),
         lambda m: f"{m.group(1)} કિમી/કલાકની તેજ હવા કપાસના ઊંચા છોડને પાડી શકે છે."),
         
        (re.compile(r"warm temperatures \(([\d\.]+)°c\) and high humidity \((\d+)%\) favor boll rot pathogens\.", re.I),
         lambda m: f"ગરમ તાપમાન ({m.group(1)}°C) અને વધુ ભેજ ({m.group(2)}%) બોલ રોટ (રોગ) ના જંતુઓને પ્રોત્સાહન આપે છે."),
         
        (re.compile(r"significant rain chance \((\d+)%\) makes artificial irrigation redundant\.", re.I),
         lambda m: f"વરસાદની સંભાવના ({m.group(1)}%) સિંચાઈની જરૂરિયાત ઘટાડે છે."),
         
        (re.compile(r"elevated humidity \((\d+)%\) promotes cercospora leaf spot disease\.", re.I),
         lambda m: f"વધુ ભેજ ({m.group(1)}%) ટીક્કા રોગના જીવાતોને વધારે છે."),
         
        (re.compile(r"maximum temperature of ([\d\.]+)°c can cause moisture stress during pegging/flowering\.", re.I),
         lambda m: f"મહત્તમ તાપમાન {m.group(1)}°C ફૂલ આવવાના સમયે ભેજ ઘટાડી શકે છે."),
         
        (re.compile(r"heavy rain \((\d+)%\) is forecasted, which helps maintain water levels\.", re.I),
         lambda m: f"ભારે વરસાદની ({m.group(1)}%) સંભાવના છે, જે પાણીનું સ્તર જાળવવામાં મદદ કરશે."),
         
        (re.compile(r"hot \(([\d\.]+)°c\) and dry weather may dry out paddy fields\.", re.I),
         lambda m: f"ગરમ ({m.group(1)}°C) અને સૂકું વાતાવરણ ડાંગરના ખેતરોને સૂકવી શકે છે."),
         
        (re.compile(r"low temperatures \(([\d\.]+)°c\) can delay seedling development\.", re.I),
         lambda m: f"નીચું તાપમાન ({m.group(1)}°C) ધરુના વિકાસમાં વિલંબ કરી શકે છે."),
         
        (re.compile(r"cool temperatures \(([\d\.]+)°c\) favor wheat tillering stage\.", re.I),
         lambda m: f"હળવું ઠંડુ તાપમાન ({m.group(1)}°C) ઘઉંના વિકાસ માટે અનુકૂળ છે."),
         
        (re.compile(r"near-freezing temperature \(([\d\.]+)°c\) indicates high frost danger\.", re.I),
         lambda m: f"શૂન્યની નજીકનું તાપમાન ({m.group(1)}°C) અતિશય ઝાકળ/બરફનું જોખમ દર્શાવે છે."),
         
        (re.compile(r"warm temperatures \(([\d\.]+)°c\) during grain development can cause premature ripening\.", re.I),
         lambda m: f"દાણાના વિકાસ દરમિયાન ગરમ તાપમાન ({m.group(1)}°C) અકાળે પાક પકવી શકે છે."),
         
        (re.compile(r"rain \((\d+)%\) during flowering can wash pollen and lead to ergot disease\.", re.I),
         lambda m: f"ફૂલ આવવાના સમયે વરસાદ ({m.group(1)}%) પરાગરજ ધોઈ શકે છે અને અર્ગટ રોગનું કારણ બની શકે છે."),
         
        (re.compile(r"extreme heat \(([\d\.]+)°c\) during grain filling reduces yields\.", re.I),
         lambda m: f"દાણા ભરાવાના સમયે અતિશય ગરમી ({m.group(1)}°C) ઊપજ ઘટાડે છે."),
         
        (re.compile(r"high winds \(([\d\.]+)\s*kph\) can blow over mature bajra plants\.", re.I),
         lambda m: f"તેજ પવન ({m.group(1)} કિમી/કલાક) પાકેલા બાજરીના છોડને પાડી શકે છે."),

        # Daily summary segments
        (re.compile(r"today's weather is (.+)\.", re.I),
         lambda m: f"આજનું હવામાન {translate_weather_text(m.group(1), 'gu')} રહેશે."),
         
        (re.compile(r"heavy rain is expected (.+)\.", re.I),
         lambda m: f"{'સવારે' if 'morning' in m.group(1).lower() else ('બપોરે' if 'afternoon' in m.group(1).lower() else ('સાંજે ૫ વાગ્યા પછી' if '5 pm' in m.group(1).lower() else 'આજે રાત્રે'))} ભારે વરસાદની સંભાવના છે."),
         
        (re.compile(r"significant rainfall \((\d+)% chance\) is expected today\.", re.I),
         lambda m: f"આજે નોંધપાત્ર વરસાદ ({m.group(1)}% સંભાવના) ની અપેક્ષા છે.")
    ],
    "hi": [
        (re.compile(r"Expected on ([\d-]+) during the (\w+)", re.I),
         lambda m: f"{m.group(1)} को {_translate_period_hi(m.group(2))} के दौरान अपेक्षित"),
         
        (re.compile(r"heavy rain is expected with a (\d+)% probability\.", re.I),
         lambda m: f"भारी बारिश की {m.group(1)}% संभावना है।"),
         
        (re.compile(r"moderate rain is expected with a (\d+)% chance\.", re.I),
         lambda m: f"मध्यम बारिश की {m.group(1)}% संभावना है।"),
         
        (re.compile(r"thunderstorms are forecasted with status: '(.+)'\.", re.I),
         lambda m: f"आंधी-तूफान का अनुमान है: '{translate_weather_text(m.group(1), 'hi')}'।"),
         
        (re.compile(r"strong winds up to ([\d\.]+) kph are expected\.", re.I),
         lambda m: f"लगभग {m.group(1)} किमी प्रति घंटे की रफ्तार से तेज हवा चलने की उम्मीद है।"),
         
        (re.compile(r"extreme temperatures reaching ([\d\.]+)°c are forecasted\.", re.I),
         lambda m: f"अत्यधिक तापमान {m.group(1)}°C तक पहुंचने का अनुमान है।"),
         
        (re.compile(r"temperatures expected to drop to ([\d\.]+)°c\.", re.I),
         lambda m: f"तापमान घटकर {m.group(1)}°C तक जाने की उम्मीद है।"),
         
        (re.compile(r"near freezing temperatures reaching ([\d\.]+)°c are expected, which causes frost damage\.", re.I),
         lambda m: f"ठंड बढ़ने से तापमान {m.group(1)}°C तक गिरने की उम्मीद है, जिससे पाले का नुकसान हो सकता है।"),
         
        (re.compile(r"high solar uv index of ([\d\.]+) is forecasted\.", re.I),
         lambda m: f"उच्च सौर यूवी सूचकांक {m.group(1)} का अनुमान है।"),
         
        (re.compile(r"relative humidity levels are high at (\d+)%\.", re.I),
         lambda m: f"हवा में सापेक्ष आर्द्रता का स्तर {m.group(1)}% तक उच्च है।"),
         
        (re.compile(r"relative humidity levels are low at (\d+)%\.", re.I),
         lambda m: f"हवा में सापेक्ष आर्द्रता का स्तर {m.group(1)}% तक कम है।"),
         
        (re.compile(r"hail is predicted with status '(.+)' on ([\d-]+)\.", re.I),
         lambda m: f"दिनांक {m.group(2)} को ओलावृष्टि का अनुमान है: '{translate_weather_text(m.group(1), 'hi')}'।"),
         
        # General advisories
        (re.compile(r"heavy rain \((\d+)%\) is forecasted, which saturates soil natural fields\.", re.I),
         lambda m: f"भारी बारिश ({m.group(1)}%) का अनुमान है, जो खेतों को अत्यधिक गीला कर देगी।"),
         
        (re.compile(r"moderate rain \((\d+)%\) predicted\.", re.I),
         lambda m: f"मध्यम बारिश ({m.group(1)}%) की संभावना है।"),
         
        (re.compile(r"winds up to ([\d\.]+) kph are predicted\.", re.I),
         lambda m: f"{m.group(1)} किमी/घंटे की रफ्तार से हवा चलने का अनुमान है।"),
         
        (re.compile(r"uv index is high \(([\d\.]+)\), causing severe water evaporation\.", re.I),
         lambda m: f"यूवी सूचकांक उच्च ({m.group(1)}) है, जिससे तेजी से वाष्पीकरण होगा।"),
         
        (re.compile(r"high temperature \(([\d\.]+)°c\) increases crop water requirement\.", re.I),
         lambda m: f"उच्च तापमान ({m.group(1)}°C) फसल की पानी की आवश्यकता को बढ़ाता है।"),
         
        (re.compile(r"cold temperature \(([\d\.]+)°c\) could lead to frost formation\.", re.I),
         lambda m: f"कम तापमान ({m.group(1)}°C) से पाला पड़ने की संभावना बढ़ जाती है।"),
         
        (re.compile(r"high humidity \((\d+)%\) creates favorable conditions for fungal diseases\.", re.I),
         lambda m: f"हवा में उच्च आर्द्रता ({m.group(1)}%) कवक रोगों के लिए अनुकूल वातावरण बनाती है।"),

        # Crop advisories description/recommendation mapping
        (re.compile(r"heavy rain \((\d+)%\) predicted on ([\d-]+) will wash away chemicals and waterlog soil\.", re.I),
         lambda m: f"दिनांक {m.group(2)} को अनुमानित भारी बारिश ({m.group(1)}%) रसायनों को बहा देगी और मिट्टी में जलभराव कर देगी।"),
         
        (re.compile(r"strong winds of ([\d\.]+) kph may cause lodging of tall cotton stalks\.", re.I),
         lambda m: f"{m.group(1)} किमी/घंटे की तेज हवा कपास के लंबे पौधों को गिरा सकती है।"),
         
        (re.compile(r"warm temperatures \(([\d\.]+)°c\) and high humidity \((\d+)%\) favor boll rot pathogens\.", re.I),
         lambda m: f"गर्म तापमान ({m.group(1)}°C) और उच्च आर्द्रता ({m.group(2)}%) बॉल रॉट रोगजनकों को बढ़ावा देते हैं।"),
         
        (re.compile(r"significant rain chance \((\d+)%\) makes artificial irrigation redundant\.", re.I),
         lambda m: f"बारिश की संभावना ({m.group(1)}%) कृत्रिम सिंचाई को निरर्थक बनाती है।"),
         
        (re.compile(r"elevated humidity \((\d+)%\) promotes cercospora leaf spot disease\.", re.I),
         lambda m: f"बढ़ी हुई आर्द्रता ({m.group(1)}%) टिक्टा रोग के रोगजनकों को बढ़ावा देती है।"),
         
        (re.compile(r"maximum temperature of ([\d\.]+)°c can cause moisture stress during pegging/flowering\.", re.I),
         lambda m: f"अधिकतम तापमान {m.group(1)}°C फूल आने के समय नमी का तनाव पैदा कर सकता है।"),
         
        (re.compile(r"heavy rain \((\d+)%\) is forecasted, which helps maintain water levels\.", re.I),
         lambda m: f"भारी बारिश ({m.group(1)}%) का अनुमान है, जो पानी का स्तर बनाए रखने में मदद करेगी।"),
         
        (re.compile(r"hot \(([\d\.]+)°c\) and dry weather may dry out paddy fields\.", re.I),
         lambda m: f"गर्म ({m.group(1)}°C) और शुष्क मौसम धान के खेतों को सुखा सकता है।"),
         
        (re.compile(r"low temperatures \(([\d\.]+)°c\) can delay seedling development\.", re.I),
         lambda m: f"कम तापमान ({m.group(1)}°C) पौधों के विकास में देरी कर सकता है।"),
         
        (re.compile(r"cool temperatures \(([\d\.]+)°c\) favor wheat tillering stage\.", re.I),
         lambda m: f"ठंडा मौसम ({m.group(1)}°C) गेहूं के कल्ले फूटने के लिए अनुकूल है।"),
         
        (re.compile(r"near-freezing temperature \(([\d\.]+)°c\) indicates high frost danger\.", re.I),
         lambda m: f"शून्य के करीब तापमान ({m.group(1)}°C) अत्यधिक पाले का खतरा दर्शाता है।"),
         
        (re.compile(r"warm temperatures \(([\d\.]+)°c\) during grain development can cause premature ripening\.", re.I),
         lambda m: f"दाना बनने के दौरान गर्म तापमान ({m.group(1)}°C) समय से पहले पकने का कारण बन सकता है।"),
         
        (re.compile(r"rain \((\d+)%\) during flowering can wash pollen and lead to ergot disease\.", re.I),
         lambda m: f"फूल आने के दौरान बारिश ({m.group(1)}%) परागकणों को बहा सकती है और अरगट रोग का कारण बन सकती है।"),
         
        (re.compile(r"extreme heat \(([\d\.]+)°c\) during grain filling reduces yields\.", re.I),
         lambda m: f"दाना भरने के दौरान अत्यधिक गर्मी ({m.group(1)}°C) उपज को कम करती है।"),
         
        (re.compile(r"high winds \(([\d\.]+)\s*kph\) can blow over delicate crops with mulch or shelter\.", re.I),
         lambda m: f"तेज हवाएं ({m.group(1)} किमी/घंटा) नाजुक फसलों को गिरा सकती हैं।"),

        # Daily summary segments
        (re.compile(r"today's weather is (.+)\.", re.I),
         lambda m: f"आज का मौसम {translate_weather_text(m.group(1), 'hi')} रहेगा।"),
         
        (re.compile(r"heavy rain is expected (.+)\.", re.I),
         lambda m: f"{'सुबह' if 'morning' in m.group(1).lower() else ('दोपहर में' if 'afternoon' in m.group(1).lower() else ('शाम ५ बजे के बाद' if '5 pm' in m.group(1).lower() else 'आज रात'))} भारी बारिश की उम्मीद है।"),
         
        (re.compile(r"significant rainfall \((\d+)% chance\) is expected today\.", re.I),
         lambda m: f"आज भारी बारिश ({m.group(1)}% संभावना) होने की संभावना है।")
    ]
}

def translate_single_sentence(text: str, lang: str) -> str:
    """Translates a single sentence segment using exact match or dynamic pattern match."""
    trimmed = text.strip()
    if not trimmed:
        return ""
        
    has_dot = trimmed.endswith(".")
    query = trimmed[:-1] if has_dot else trimmed
    query = query.strip()
    lower = query.lower()
    
    # 1. Exact match lookups (dot-agnostic)
    translations = WEATHER_TRANSLATIONS[lang]
    resolved = None
    for k, v in translations.items():
        k_clean = k.strip().rstrip(".")
        if k_clean.lower() == lower:
            resolved = v.rstrip(".")
            break
            
    if resolved:
        return resolved + "." if has_dot else resolved
        
    # 2. Dynamic pattern match lookups
    for pattern, formatter in DYNAMIC_PATTERNS.get(lang, []):
        match = pattern.match(query) or pattern.match(query + ".")
        if match:
            try:
                res = formatter(match)
                res_clean = res.strip().rstrip(".")
                return res_clean + "." if has_dot else res_clean
            except Exception as e:
                logger.error(f"Failed formatting translation for pattern {pattern.pattern}: {e}")
                
    return trimmed

def translate_weather_text(text: str, lang: str) -> str:
    """Translates a weather related text segment or paragraph with multiple sentences."""
    if not text:
        return text
    
    lang = (lang or "en").strip().lower()[:2]
    if lang not in ["gu", "hi"]:
        return text
        
    trimmed = text.strip()
    
    # If the paragraph contains multiple sentences (delimited by dot), translate individually
    if "." in trimmed:
        sentences = [s.strip() for s in trimmed.split(".") if s.strip()]
        translated_sentences = []
        for s in sentences:
            translated_sentences.append(translate_single_sentence(s, lang))
        # Rejoin with dot and space, appending final dot if input had one
        joined = ". ".join(translated_sentences)
        if trimmed.endswith("."):
            joined += "."
        return joined
        
    return translate_single_sentence(trimmed, lang)

def localize_weather_response(data: Union[Dict[str, Any], List[Any], Any], lang: str) -> Any:
    """Recursively processes weather response dictionary to localize text fields."""
    if not lang or lang.strip().lower()[:2] not in ["gu", "hi"]:
        return data
        
    lang = lang.strip().lower()[:2]
    
    if isinstance(data, dict):
        localized = {}
        for k, v in data.items():
            if k in ["condition", "weather_condition", "title", "description", "recommended_action", 
                     "message", "recommendation", "reasons", "today_summary", "weather_summary", "risk_level",
                     "next_rain_time"]:
                if isinstance(v, str):
                    localized[k] = translate_weather_text(v, lang)
                elif isinstance(v, list):
                    localized[k] = [translate_weather_text(item, lang) if isinstance(item, str) else item for item in v]
                else:
                    localized[k] = v
            else:
                localized[k] = localize_weather_response(v, lang)
        return localized
        
    elif isinstance(data, list):
        return [localize_weather_response(item, lang) for item in data]
        
    return data
