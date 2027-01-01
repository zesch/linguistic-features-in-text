import logging
from pathlib import Path

from cassis import Cas

from py_lift.annotators.api import SEL_BaseAnnotator
from py_lift.catalog import describes
from py_lift.decorators import supported_languages
from py_lift.dkpro import T_POS

logger = logging.getLogger(__name__)


@supported_languages('de')
@describes("Word classes", label="Coarse parts of speech", creates={T_POS: ["coarseValue", "PosValue"]})
class SE_CoarsePosTagAnnotator(SEL_BaseAnnotator):
    """
    Replaces the fine-grained POS tags by coarse-grained ones, based on a mapping file.

    The new tags have types of their own, which can be counted, such as ``POS_NOUN`` and ``POS_VERB``.

    :param mapping: Name of the mapping file in ``data/pos_maps``, without ``.map``.
    :param remove_old: Remove the old POS tags.
    """

    def __init__(self, language=None, mapping: str = "de-stts-pos", remove_old: bool = True):
        super().__init__(language)
        self.pmap = self.read_pos_mapping(mapping)
        self.remove_old = remove_old

    def read_pos_mapping(self, mapping) -> dict:
        pmap = {}
        filename = Path(__file__).parent.parent / "data" / "pos_maps" / f"{mapping}.map"
        with open(filename, 'r', encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith('#'):
                    continue
                if '=' in line:
                    key, value = line.split('=', 1)
                    pmap[key.strip()] = value.strip()
        return pmap

    def _process(self, cas: Cas) -> bool:
        self.language_for(cas)  # an error if the document is not in German

        for pos in cas.select(T_POS):
            fine_tag = pos.get('PosValue')

            # if fine_tag not in self.pos_mapping, default to '*'
            mapped_tag = fine_tag if fine_tag in self.pmap else "*"
            if mapped_tag != fine_tag:
                logger.warning(
                    "fine grained POS tag '%s' not found in mapping. Using '*' as coarse tag.",
                    fine_tag,
                )

            coarse_tag = self.pmap.get(mapped_tag)
            T = cas.typesystem.get_type(self.pmap['__META_TYPE_BASE__'] + coarse_tag)
            coarse_value = coarse_tag.removeprefix("POS_") if coarse_tag != "POS" else None
            anno = T(begin=pos.get('begin'), end=pos.get('end'), PosValue=fine_tag, coarseValue=coarse_value)
            cas.add(anno)
            if self.remove_old:
                cas.remove(pos)

        return True
