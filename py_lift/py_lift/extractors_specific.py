from collections import Counter, defaultdict
from typing import List, Dict, Set, Tuple, Optional

from cassis import Cas
from py_lift.annotators.frequency import SE_TokenZipfFrequency
from py_lift.catalog import describes
from py_lift.dkpro import T_SENT, T_TOKEN, T_DEP
from py_lift.extractors import FEL_BaseExtractor, get_default_extractor_strict

@describes("Vocabulary", needs=[SE_TokenZipfFrequency])
class FE_FreqBandRatios(FEL_BaseExtractor):
    """
    Share of the words in each frequency band, from ``f1`` (rare) to ``f7`` (frequent), and of unknown words (``oov``).

    Needs `SE_TokenZipfFrequency`. Digits and punctuation are left out.
    """
    
    def __init__(self, verbose=False, strict: Optional[bool] = None):
        super().__init__(strict=strict)
        self.verbose = verbose
    
    def extract(self, cas: Cas) -> bool:
        F = self.ts.get_type("FeatureAnnotationNumeric")
        
        # Count frequency bands
        band_counts = Counter(
            band
            for freq in cas.select('org.lift.type.Frequency')
            if (band := freq.get('frequencyBand')) is not None
        )
        
        # Handle empty case
        total = sum(band_counts.values())
        if total == 0:
            return True  # or False, depending on your requirements
        
        # Define feature mappings
        feature_mappings = {
            'f1': 'Freq_Ratio_F1_PER_Token',
            'f2': 'Freq_Ratio_F2_PER_Token',
            'f3': 'Freq_Ratio_F3_PER_Token',
            'f4': 'Freq_Ratio_F4_PER_Token',
            'f5': 'Freq_Ratio_F5_PER_Token',
            'f6': 'Freq_Ratio_F6_PER_Token',
            'f7': 'Freq_Ratio_F7_PER_Token',
            'oov': 'Freq_Ratio_OOV_PER_Token'
        }
        
        # Create and add features
        for band, feature_name in feature_mappings.items():
            ratio = band_counts.get(band, 0) / total
            feature = F(name=feature_name, value=ratio, begin=0, end=0)
            cas.add(feature)

        if (self.verbose):
            self._print_distribution(band_counts, total)
        
        return True

    def _print_distribution(self, band_counts: dict, total: int):
        """Print frequency band distribution as stacked bar chart."""
        bands = list(sorted(band_counts.keys()))
        
        # Calculate ratios
        ratios = {band: band_counts.get(band, 0) / total for band in bands}
        total_ratio = sum(ratios.values())
        
        print(f"\n{'='*70}")
        print(f"Frequency Band Distribution (total: {total}, sum: {total_ratio:.4f})")
        print('='*70)
        
        # Individual bars
        for band in bands:
            ratio = ratios[band]
            percentage = ratio * 100
            bar_length = int(ratio * 50)
            bar = '█' * bar_length
            count = band_counts.get(band, 0)
            print(f"{band:>4}: {bar:<50} {percentage:5.1f}% ({count:>4})")
        
        print('='*70)
