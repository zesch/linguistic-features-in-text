from cassis import Cas
from py_lift.catalog import describes
from py_lift.decorators import supported_languages, requires_types
from py_lift.utils.core import load_lift_typesystem, is_digits_or_punct
from wordfreq import zipf_frequency
from py_lift.dkpro import T_TOKEN
from py_lift.annotators.api import SEL_BaseAnnotator


@supported_languages(
'ar',
'bn',
'bs',
'bg',
'ca',
'zh',
'hr',
'cs',
'da',
'nl',
'en',
'fi',
'fr',
'de',
'el',
'he',
'hi',
'hu',
'is',
'id',
'it',
'ja',
'ko',
'lv',
'lt',
'mk',
'ms',
'nb',
'fa',
'pl',
'pt',
'ro',
'ru',
'sk',
'sl',
'sr',
'es',
'sv',
'fi',
'ta',
'tr',
'uk',
'ur',
'vi')
@requires_types("org.lift.type.Frequency")
@describes("Vocabulary")
class SE_TokenZipfFrequency(SEL_BaseAnnotator):
    """
    Adds the word frequency to each token, on the Zipf scale from about 0 to 8, and its band from ``f1`` (rare) to ``f7``.

    Words unknown to ``wordfreq`` get the band ``oov``. Digits and punctuation are left out.
    """

    def __init__(self, language):
        super().__init__(language)
        if self.language is None:
            raise ValueError("language must be set for SE_TokenZipfFrequency")

    def _process(self, cas: Cas) -> bool:
        
        F = self.get_type("org.lift.type.Frequency")

        for token in cas.select(T_TOKEN):
            t_str = token.get_covered_text()
            if is_digits_or_punct(t_str):
                continue

            freq = zipf_frequency(t_str, self.language)
            if 2 > freq > 0:
                fb = 'f1'
            elif 3 > freq >= 2:
                fb = 'f2'
            elif 4 > freq >= 3:
                fb = 'f3'
            elif 5 > freq >= 4:
                fb = 'f4'
            elif 6 > freq >= 5:
                fb = 'f5'
            elif 7 > freq >= 6:
                fb = 'f6'
            elif freq >= 7:
                fb = 'f7'
            elif freq == 0:
                fb = 'oov'

            feature = F(begin=token.begin, end=token.end, value=freq, frequencyBand=fb)
            cas.add(feature)

        return True