"""
The annotators of this module are now in ``spelling``, ``vocabulary`` and ``pos``. Importing them from here still works.
"""
from py_lift.annotators.pos import SE_CoarsePosTagAnnotator  # noqa: F401
from py_lift.annotators.spelling import SE_RWSE_Annotator, SE_SpellErrorAnnotator  # noqa: F401
from py_lift.annotators.vocabulary import SE_AbstractnessAnnotator, SE_EvpCefrAnnotator  # noqa: F401
