import os
import sys
sys.stdout.reconfigure(encoding='utf-8')
from dotenv import load_dotenv

load_dotenv(dotenv_path=".env", verbose=True)

from src.core.translator import ContentTranslator

def test():
    translator = ContentTranslator(source_lang="en")
    
    source_text = "Welcome to Culture Dresses. Today we bring you our latest Plus Size Dress with Palazzo Collection. Presenting our exclusive 327 Collection."
    print("Source:", source_text)
    print("-" * 50)
    
    target_lang = "hi"
    translated = translator.translate_text(source_text, target_lang)
    
    print(f"Target ({target_lang}):", translated)
    print("-" * 50)
    
    # Example 2: Gujarati to Hindi
    t2 = ContentTranslator(source_lang="gu")
    src_gu = "કલ્ચર ડ્રેસિસમાં આપનું સ્વાગત છે. આજે અમે તમારા માટે અમારી નવી પ્લસ સાઇઝ ડ્રેસ વિથ પલાઝો કલેક્શન લઈને આવ્યા છીએ. રજૂ કરીએ છીએ અમારી ખાસ 327 કલેક્શન."
    print("Source (GU):", src_gu)
    translated_hi = t2.translate_text(src_gu, "hi")
    print("Target (HI):", translated_hi)
    print("-" * 50)

if __name__ == "__main__":
    test()
