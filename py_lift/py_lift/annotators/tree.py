import logging
from cassis import Cas

from py_lift.catalog import describes
from py_lift.dkpro import T_TREE, T_SENT
from py_lift.annotators.api import SEL_BaseAnnotator
from py_lift.utils.tree import TreeBuilder

logger = logging.getLogger(__name__)

@describes("Sentence structure", label="Depth of the sentences", creates={T_TREE: ["maxDepth"]})
class SE_TreeStructureAnnotator(SEL_BaseAnnotator):
    """Adds the maximum depth of the dependency tree to each sentence, as ``TreeStructure``."""

    def __init__(self):
        super().__init__(language=None)

    def _process(self, cas: Cas) -> bool:
        Tree = self.get_type(T_TREE)

        tb = TreeBuilder()

        for sentence in cas.select(T_SENT):
            tree = tb.build_tree(cas, sentence)
            # Drawing takes much longer than everything else, so it is only done if it is logged
            if logger.isEnabledFor(logging.DEBUG):
                logger.debug("Dependency tree:\n%s", tb.draw(tree))
            
            anno = Tree(
                begin=sentence.begin,
                end=sentence.end,
                maxDepth=tb._get_max_subtree_depth(tree),
            )
            cas.add(anno)

        return True