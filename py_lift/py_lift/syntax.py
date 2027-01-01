import logging

from cassis import Cas
from udapi.core.node import Node
import pprint as pp
from udapi.core.document import Document
import re
from py_lift.utils.conllu import cas_to_str
from collections import Counter
from typing import List, Dict, Union, Generator, Tuple
from py_lift.catalog import FeatureInfo
from py_lift.decorators import supported_languages
from py_lift.dkpro import *
from py_lift.utils.core import read_list
from py_lift.utils.duplicates import no_duplicates
from py_lift.utils.resources import resource_path
import statistics as stats

logger = logging.getLogger(__name__)

# TODO should be in resource file
# Di 24 Jun 2025 ( KW25 )
FINITE_VERBS_STTS = ["VVFIN", "VMFIN", "VAFIN"]
FINITE_VERBS_STTS_BROAD = ["VVFIN", "VVIMP", "VMFIN", "VAFIN", "VMIMP", "VAIMP"]
NONFINITE_VERBS_STTS_BROAD = [
    "VVPP",
    "VAPP",
    "VMPP",
    "VVINF",
    "VAINF",
    "VMINF",
    "VVIZU",
]
INFINITIVES_STTS = ["VVINF", "VAINF", "VMINF", "VVIZU"]  # maybe leave out VVIZU?
ALL_VERB_TAGS_STTS = FINITE_VERBS_STTS_BROAD + NONFINITE_VERBS_STTS_BROAD
FINITE_MOD_AUX_STTS = ["VMFIN", "VAFIN"]

# TIGER_SUBJ_LABELS = ["SB", "EP"]  # the inclusion of expletives (EP) is sorta debatable
TIGER_LEX_NOUN_POS = ["NN", "NE"]

T_STRUCT = "org.lift.type.Structure"

DEFAULT_FEATLIST = [
    T_LEMMA,
    T_POS,
    T_DEP,
]

MAP_FEAT_TO_KEY_ATTRIB = {
    T_LEMMA: "value",
    T_POS: "PosValue",
    T_DEP: "DependencyType",
}


# All features of FE_CasToTree. The descriptions say what the code calculates, also where the name suggests something else.
SYNTAX_FEATURES = [
    FeatureInfo(
        "Average_Sentence_Length",
        "Text length",
        "Tokens per sentence, including punctuation.",
    ),
    FeatureInfo(
        "Average_Number_Of_Verbs",
        "Word classes",
        "Verbs per sentence.",
    ),
    FeatureInfo(
        "Average_Number_Of_Finite_Verbs",
        "Word classes",
        "Finite verbs per sentence. Imperatives do not count.",
    ),
    FeatureInfo(
        "Proportion_of_modal_verbs_out_of_all_verbs",
        "Word classes",
        "Share of modal verbs among all verbs.",
    ),
    FeatureInfo(
        "Personal_pronouns_per_1k_tokens",
        "Word classes",
        "Personal and reflexive pronouns per 1,000 tokens.",
    ),
    FeatureInfo(
        "Relative_pronouns_per_1k_tokens",
        "Word classes",
        "Relative pronouns per 1,000 tokens.",
    ),
    FeatureInfo(
        "Conjunctions_per_1k_tokens",
        "Word classes",
        'Coordinating conjunctions, such as "und" or "aber", per 1,000 tokens.',
    ),
    FeatureInfo(
        "Subordinators_per_1k_tokens",
        "Word classes",
        'Subordinating conjunctions, such as "weil" or "um", per 1,000 tokens.',
    ),
    FeatureInfo(
        "Adpositions_per_1k_tokens",
        "Word classes",
        "Prepositions, postpositions and the right part of circumpositions per 1,000 tokens.",
    ),
    FeatureInfo(
        "Prepositions_per_1k_tokens",
        "Word classes",
        'Prepositions, including those joined with an article such as "im", per 1,000 tokens.',
    ),
    FeatureInfo(
        "Postpositions_per_1k_tokens",
        "Word classes",
        'Postpositions, such as "zufolge", per 1,000 tokens.',
    ),
    FeatureInfo(
        "Average_Tree_Depth",
        "Sentence structure",
        "Depth of the dependency tree of a sentence, averaged over all sentences.",
    ),
    FeatureInfo(
        "Average_Dependency_Length_All",
        "Sentence structure",
        "Average distance between a word and its head, in tokens. Punctuation marks count as words.",
    ),
    FeatureInfo(
        "Average_Dependency_Length_Left",
        "Sentence structure",
        "Average distance between a word and its head, only for words that stand before their head.",
    ),
    FeatureInfo(
        "Average_Dependency_Length_Right",
        "Sentence structure",
        "Average distance between a word and its head, only for words that stand after their head.",
    ),
    FeatureInfo(
        "Average_Maximal_Dependency_Length",
        "Sentence structure",
        "Longest distance between a word and its head in a sentence, averaged over all sentences.",
    ),
    FeatureInfo(
        "Average_number_of_dependents_for_FINITE_VERBS_STTS_BROAD",
        "Sentence structure",
        "Number of words that depend directly on a finite verb or imperative. Not an exact average: each number that occurs counts once, and 0 always counts.",
    ),
    FeatureInfo(
        "Average_number_of_dependents_for_NONFINITE_VERBS_STTS_BROAD",
        "Sentence structure",
        "Number of words that depend directly on an infinitive or participle. Not an exact average, as for finite verbs.",
    ),
    FeatureInfo(
        "Average_number_of_dependents_for_LEXICAL_NOUNS_STTS",
        "Sentence structure",
        "Number of words that depend directly on a noun or name. Not an exact average, as for finite verbs.",
    ),
    FeatureInfo(
        "Average_Size_Of_Lexical_NP",
        "Sentence structure",
        "Tokens per noun phrase, including everything that depends on the noun, such as relative clauses.",
    ),
    FeatureInfo(
        "Proportion_S_without_verb",
        "Sentence structure",
        "Share of the sentences without any verb.",
    ),
    FeatureInfo(
        "Proportion_S_without_finite_verb",
        "Sentence structure",
        "Share of the sentences without a finite verb. Imperatives do not count as finite.",
    ),
    FeatureInfo(
        "Proportion_of_subjectless_finite_verbs",
        "Sentence structure",
        "Share of the finite verbs without a subject of their own.",
    ),
    FeatureInfo(
        "Proportion_of_coordination_between_verbs",
        "Sentence structure",
        "Share of the coordinations with a conjunction that connect two verbs.",
    ),
    FeatureInfo(
        "Share_of_conj_uses_without_left_clause",
        "Sentence structure",
        'Share of the uses of "und" that do not connect to anything before, as at the start of a sentence.',
    ),
    FeatureInfo(
        "Proportion_of_Subj_Vfin_Inversions",
        "Verb position",
        'Share of the subjects that stand after their finite verb, as in "Heute kommt sie".',
    ),
    FeatureInfo(
        "Proportion_of_canonical_brackets",
        "Verb position",
        'Share of the verbal brackets with the modal verb first, as in "Sie will das Buch lesen". Only brackets with a finite modal verb count.',
    ),
    FeatureInfo(
        "Proportion_of_switched_brackets",
        "Verb position",
        'Share of the verbal brackets with the modal verb last, as in "Lesen will sie das Buch" or "weil sie lesen will".',
    ),
    FeatureInfo(
        "Proportion_of_brackets_with_empty_midfields",
        "Verb position",
        'Share of the brackets with the modal verb first that have nothing between the two verbs, as in "Sie will lesen".',
    ),
    FeatureInfo(
        "Proportion_of_missing_verbal_brackets",
        "Verb position",
        "Always 0 at present, because modal verbs without a second verb are not counted.",
    ),
]
_SYNTAX_FEATURE_NAMES = frozenset(feature.name for feature in SYNTAX_FEATURES)


class StuffRegistry:
    """Collects the counts of all sentences, from which `FE_CasToTree` calculates the features."""

    def __init__(self):
        self.dependency_length_distribution_per_rel_type = {}
        self.dependents_count_distribution_per_verb_type = {}

        # Universal
        self.max_dep_lengths = []  # list of int
        self.sent_lengths = []  # list of int
        self.tree_depths = []  # list of int

        # LG-specific
        self.finite_verb_counts = []  # list of int
        self.total_verb_counts = []  # list of int
        self.modal_verb_counts = []  # list of int
        self.position_of_subj_relative_to_vfin = (
            []
        )  # list of int (where 1 signifies S after Vfin, and -1 the opposite order)
        self.subj_less_verbs = []  # list of int
        self.lex_np_sizes = []  # list of int

        self.substituting_pronoun_counts = []  # list of int
        self.attributive_pronoun_counts = []  # list of int
        self.personal_pronoun_counts = []  # list of int

        self.adposition_counts = []  # list of int
        self.preposition_counts = []  # list of int
        self.postposition_counts = []  # list of int

        self.relative_pronoun_counts = []  # list of int

        self.conjunction_counts = []  # list of int

        self.subordinator_counts = []  # list of int

        self.coordination_is_between_verbs = []  # list of bool

        self.rels_of_conjunctions = Counter()  # counter for deprel-strings as keys

        # list of int ONLY DE
        self.verbal_bracket_cands = []


@supported_languages("de")
class FE_CasToTree:
    """
    Calculates all features in ``SYNTAX_FEATURES`` from the dependency trees of a German document.

    Needs POS tags from the STTS and dependencies with TIGER labels, as `Spacy_Preprocessor` creates them.
    `extract` adds the features. `annotate` marks some kinds of words, such as substituting pronouns, as structures.

    Example: ``FE_CasToTree("_InitialView", cas.typesystem, "de", False).extract(cas)``

    :param layer: Name of the view with the text. ``_InitialView`` is the default view.
    :param ts: Type system of the document.
    :param language: Only ``de``.
    :param ud: ``False``. There are no resources for Universal Dependencies yet.
    """

    features = SYNTAX_FEATURES

    def __init__(self, layer, ts, language, ud):
        # TODO do we need the option of selecting from multiple different tagsets for a given language?
        if language not in self.supported_languages:
            raise ValueError(f"{language} is not a supported language.")
        self.ts = ts
        self.layer = layer
        self.offset2label_map = {}
        self.language = language
        self.ud = ud

        if self.ud != "UD":
            postagset = "stts"
            syntagset = "tiger"
        else:
            postagset = "ud"
            syntagset = "ud"

        file_path = resource_path(f"substituting_pronouns/substituting_pronouns_{language}_{postagset}.txt")
        self.substituting_pronouns = read_list(file_path)

        file_path = resource_path(f"attributive_pronouns/attributive_pronouns_{language}_{postagset}.txt")
        self.attributive_pronouns = read_list(file_path)

        file_path = resource_path(f"junktors/junktors_{language}_{syntagset}.txt")
        with file_path.open("r", encoding="utf-8") as f:
            js = [line.strip() for line in f]
        self.junktor_form, self.junktor_rel = re.split("\t", js[0])

        file_path = resource_path(f"expletives/expletives_{language}_{syntagset}.txt")
        with file_path.open("r", encoding="utf-8") as f:
            js = [line.strip() for line in f]
            expletive_form_list, expletive_rel_list = re.split("\t", js[0])
        self.expletive_forms = re.split(r"\s*,\s*", expletive_form_list)
        self.expletive_rels = re.split(r"\s*,\s*", expletive_rel_list)

        file_path = resource_path(f"finite_verb_postags/finite_verb_postags_{language}_{postagset}.txt")
        self.finite_verb_tags = read_list(file_path)

        file_path = resource_path(f"verb_postags/verb_postags_{language}_{postagset}.txt")
        self.verb_postags = read_list(file_path)

        file_path = resource_path(f"modal_verb_postags/modal_verb_postags_{language}_{postagset}.txt")
        self.modal_verb_postags = read_list(file_path)

        file_path = resource_path(f"modal_verb_postags/finite_modal_verb_postags_{language}_{postagset}.txt")
        self.finite_modal_verb_postags = read_list(file_path)

        file_path = resource_path(f"verb_postags/nonfinite_verb_postags_{language}_{postagset}.txt")
        self.nonfinite_verb_postags = read_list(file_path)

        file_path = resource_path(f"conjunctions/default_conjunction_{language}.txt")
        self.default_conjunction = read_list(file_path)[0]

        file_path = resource_path("tiger_syntax/subject_labels.txt")
        self.subject_labels = read_list(file_path)

        file_path = resource_path("tiger_syntax/conjunction_labels.txt")
        self.conjunction_labels = read_list(file_path)

        file_path = resource_path(f"personal_pronouns/personal_and_reflexive_pronouns_{language}_{postagset}.txt")
        self.personal_and_reflexive_pronouns = read_list(file_path)

        file_path = resource_path(f"adpositions/adposition_postags_{language}_{postagset}.txt")
        self.adposition_postags = read_list(file_path)

        file_path = resource_path(f"adpositions/preposition_postags_{language}_{postagset}.txt")
        self.preposition_postags = read_list(file_path)

        file_path = resource_path(f"adpositions/postposition_postags_{language}_{postagset}.txt")
        self.postposition_postags = read_list(file_path)

    @no_duplicates
    def annotate(self, cas, language):
        view = cas.get_view(self.layer)

        self._fill_offset_map(view)

        # DEFAULT_JUNCTOR = "und"
        # junctor_list = [DEFAULT_JUNCTOR]

        myconstraints = {T_POS: self.substituting_pronouns}
        self._annotate_custom_struct(view, "PRON_SUBST", myconstraints)

        myconstraints = {T_POS: self.attributive_pronouns}
        self._annotate_custom_struct(view, "PRON_ATTRIB", myconstraints)

        # TODO condition dependency type on ud or not
        myconstraints = {T_DEP: [self.junktor_rel], T_LEMMA: [self.junktor_form]}
        self._annotate_custom_struct(view, "JUNKTOR", myconstraints)

        myconstraints = {T_DEP: self.expletive_rels, T_LEMMA: self.expletive_forms}
        self._annotate_custom_struct(view, "EXPLETIVE", myconstraints)

    def _fill_offset_map(self, view):
        for FEAT in DEFAULT_FEATLIST:
            self.offset2label_map[FEAT] = {}
            items = view.select(FEAT)
            if FEAT != T_DEP:
                for item in items:
                    self.offset2label_map[FEAT][(item.begin, item.end)] = item.get(
                        MAP_FEAT_TO_KEY_ATTRIB[FEAT]
                    )
            else:
                # <dependency:Dependency xmi:id="519" Governor="12" Dependent="11" DependencyType="nk" flavor="basic" sofa="2"/>
                for deprel in items:
                    rellabel = deprel.get(MAP_FEAT_TO_KEY_ATTRIB[FEAT])
                    governed = deprel.get("Dependent")
                    g_start = governed.begin
                    g_end = governed.end
                    self.offset2label_map[FEAT][(g_start, g_end)] = rellabel

    def _annotate_custom_struct(self, view: Cas, struct_name: str, constraints: Dict):
        """
        Annotate structures defined in terms of pos, dep and lemma etc features.
        * We're looking to annotate individual Tokens here!
        * This method is just annotating structures, there is no counting being done here.

        The features are given as layers/types in terms of the typesystem.
        Acceptable values for pos, dep and lemma are specified in the constraints dictionary.
        The layer (pos, dep , lemma) serves as key and possible values are given in a list.
        The values need to be fully spelled out - regex are not ok.

        When multiple features are specified we search for hits for each and at the end
        retain the intersection: that is, all features need to apply simultaneously.

        """
        matches = {}
        for CURR_FEAT in constraints:
            matches[CURR_FEAT] = set()
            ok_values = [item.lower() for item in constraints[CURR_FEAT]]

            cands = view.select(CURR_FEAT)
            for cand in cands:
                value = cand.get(MAP_FEAT_TO_KEY_ATTRIB[CURR_FEAT])
                if not isinstance(value, str):
                    continue
                if value.lower() not in ok_values:
                    continue

                if CURR_FEAT != T_DEP:
                    begin = getattr(cand, "begin", None)
                    end = getattr(cand, "end", None)
                    if begin is None or end is None:
                        continue
                    matches[CURR_FEAT].add((begin, end))
                else:
                    dependent = cand.get("Dependent")
                    if dependent is None:
                        continue
                    begin = getattr(dependent, "begin", None)
                    end = getattr(dependent, "end", None)
                    if begin is None or end is None:
                        continue
                    matches[CURR_FEAT].add((begin, end))

        sublists = [matches[kee] for kee in matches.keys()]
        final_matches = set.intersection(*sublists)
        for fm in final_matches:
            F = self.ts.get_type(T_STRUCT)
            feature = F(name=struct_name, begin=fm[0], end=fm[1])
            view.add(feature)

    def _annotate_distant_verbal_brackets(
        self,
        node: Node,
        cas: Cas,
        finitemodeauxtags=FINITE_MOD_AUX_STTS,
        nonfinitetags=NONFINITE_VERBS_STTS_BROAD,
    ):
        """
        The code assumes that we're iterating sentences
        in the udapi mode unlike the other annotation methods
        which just are based on selecting items from the cas.
        Therefore, we currently simply call this from within extract.

        Maybe it would be cleaner to write code that
        a) finds potential LSKs based on cas,
        b)  retrieves the sentences based on the coordinates of the token
        c) and then processes the sentence in udapi node form

        """
        bracket_candidates = []
        for d in node.descendants:
            if d.xpos in finitemodeauxtags:
                infdep = None
                for kid in d.children:
                    if kid.xpos in nonfinitetags:
                        infdep = kid
                if infdep is None:
                    pass
                    # bracket_candidates.append(999)
                else:
                    if infdep.ord - d.ord > 1:
                        name = "LSK"
                        F = self.ts.get_type(T_STRUCT)
                        feature = F(
                            name=name,
                            begin=int(d.misc["t_start"]),
                            end=int(d.misc["t_end"]),
                        )
                        cas.add(feature)
                        name = "RSK"
                        F = self.ts.get_type(T_STRUCT)
                        feature = F(
                            name=name,
                            begin=int(infdep.misc["t_start"]),
                            end=int(infdep.misc["t_end"]),
                        )
                        cas.add(feature)

                    else:
                        pass
        return bracket_candidates

    @no_duplicates
    def extract(self, cas):
        # TODO find out author id ~ file name from  metadatastringfield  within cas

        META_FEAT = (
            "de.tudarmstadt.ukp.dkpro.core.api.metadata.type.MetaDataStringField"
        )
        meta_feats = cas.select(META_FEAT)
        outfile = "undefined.xmi"
        for meta_feat in meta_feats:
            if meta_feat.get("key") == "_author_id":
                outfile = meta_feat.get("value") + "_modded.xmi"
        view = cas.get_view(self.layer)
        if not view.select(T_SENT):
            logger.warning("No sentences found in view '%s', so no syntax features are added.", self.layer)
            return False
        registry = StuffRegistry()

        # TODO: get rid of the magic number below; only used for debugging
        MAXSENT = 2000
        sct = 0
        for sent in view.select(T_SENT):
            # This is doing the main work:
            # We're filling up the registry with info in this loop
            # across the conllu tree form of the sentences.

            self._register_stuff(view, registry, sent)

            sct += 1
            if sct > MAXSENT:
                break

        NUM_FEATURE = "org.lift.type.FeatureAnnotationNumeric"
        REF_TEXT_SIZE = 1000

        # register rels of `und`` without a preceding left clause
        # in STTS these uses have the rel `ju`
        JUNCTOR_REL = "ju"
        try:
            share_of_conj_uses_without_left_clause = round(
                float(
                    registry.rels_of_conjunctions[JUNCTOR_REL]
                    / sum(registry.rels_of_conjunctions.values())
                ),
                2,
            )
        except:
            share_of_conj_uses_without_left_clause = 0.0

        logger.debug(
            "Share_of_conj_uses_without_left_clause %s",
            share_of_conj_uses_without_left_clause,
        )
        self._add_feat_to_cas(
            cas,
            "Share_of_conj_uses_without_left_clause",
            NUM_FEATURE,
            share_of_conj_uses_without_left_clause,
        )

        ###

        doc_length = sum(registry.sent_lengths)

        normalized_conjunction_proportion = round(
            (REF_TEXT_SIZE * float(sum(registry.conjunction_counts) / doc_length)), 2
        )
        logger.debug("CONJUNCTIONS_PER_1000 %s", normalized_conjunction_proportion)
        self._add_feat_to_cas(
            cas,
            "Conjunctions_per_1k_tokens",
            NUM_FEATURE,
            normalized_conjunction_proportion,
        )

        for pos_class in registry.dependents_count_distribution_per_verb_type:
            self._add_feat_to_cas(
                cas,
                "Average_number_of_dependents_for_" + pos_class,
                NUM_FEATURE,
                stats.mean(
                    registry.dependents_count_distribution_per_verb_type[pos_class]
                ),
            )

        normalized_subordinator_proportion = round(
            (REF_TEXT_SIZE * float(sum(registry.subordinator_counts) / doc_length)), 2
        )
        logger.debug("SUBORDINATORS_PER_1000 %s", normalized_subordinator_proportion)
        self._add_feat_to_cas(
            cas,
            "Subordinators_per_1k_tokens",
            NUM_FEATURE,
            normalized_subordinator_proportion,
        )

        ###

        normalized_adposition_proportion = round(
            (REF_TEXT_SIZE * float(sum(registry.adposition_counts) / doc_length)), 2
        )
        logger.debug("ADPOSITIONS_PER_1000 %s", normalized_adposition_proportion)
        self._add_feat_to_cas(
            cas,
            "Adpositions_per_1k_tokens",
            NUM_FEATURE,
            normalized_adposition_proportion,
        )

        ###

        normalized_preposition_proportion = round(
            (REF_TEXT_SIZE * float(sum(registry.preposition_counts) / doc_length)), 2
        )
        logger.debug("PREPOSITIONS_PER_1000 %s", normalized_preposition_proportion)
        self._add_feat_to_cas(
            cas,
            "Prepositions_per_1k_tokens",
            NUM_FEATURE,
            normalized_preposition_proportion,
        )

        ###

        normalized_postposition_proportion = round(
            (REF_TEXT_SIZE * float(sum(registry.postposition_counts) / doc_length)), 2
        )
        logger.debug("POSTPOSITIONS_PER_1000 %s", normalized_postposition_proportion)
        self._add_feat_to_cas(
            cas,
            "Postpositions_per_1k_tokens",
            NUM_FEATURE,
            normalized_postposition_proportion,
        )

        ###

        normalized_relative_pronoun_proportion = round(
            (REF_TEXT_SIZE * float(sum(registry.relative_pronoun_counts) / doc_length)),
            2,
        )
        logger.debug(
            "RELATIVE_PRONOUNS_PER_1000 %s", normalized_relative_pronoun_proportion
        )
        self._add_feat_to_cas(
            cas,
            "Relative_pronouns_per_1k_tokens",
            NUM_FEATURE,
            normalized_relative_pronoun_proportion,
        )

        ###

        # normalized_attributive_pronoun_proportion = round(
        #   (
        #       REF_TEXT_SIZE
        #       * float(sum(registry.attributive_pronoun_counts) / doc_length)
        #   ),
        #   2,
        # )
        # print(
        #   "ATTRIBUTIVE_PRONOUNS_PER_1000 %s"
        #   % normalized_attributive_pronoun_proportion
        # )
        # self._add_feat_to_cas(
        #   cas,
        #   "Attributive_pronouns_per_1k_tokens",
        #   NUM_FEATURE,
        #   normalized_attributive_pronoun_proportion,
        # )

        ###

        # normalized_substituting_pronoun_proportion = round(
        #   (
        #       REF_TEXT_SIZE
        #       * float(sum(registry.substituting_pronoun_counts) / doc_length)
        #   ),
        #   2,
        # )

        # print(
        #   "SUBSTITUTING_PRONOUNS_PER_1000 %s"
        #   % normalized_substituting_pronoun_proportion
        # )
        # self._add_feat_to_cas(
        #   cas,
        #   "Substituting_pronouns_per_1k_tokens",
        #   NUM_FEATURE,
        #   normalized_substituting_pronoun_proportion,
        # )

        ###

        # normalized_pronoun_proportion = round(
        #   (
        #       REF_TEXT_SIZE
        #       * float(
        #           sum(
        #               registry.substituting_pronoun_counts
        #               + registry.attributive_pronoun_counts
        #           )
        #           / doc_length
        #       )
        #   ),
        #   2,
        # )
        # print("PRONOUNS_PER_1000 %s" % normalized_pronoun_proportion)
        # self._add_feat_to_cas(
        #   cas, "Pronouns_per_1k_tokens", NUM_FEATURE, normalized_pronoun_proportion
        # )

        normalized_personal_pronoun_proportion = round(
            (REF_TEXT_SIZE * float(sum(registry.personal_pronoun_counts) / doc_length)),
            2,
        )
        logger.debug(
            "PERSONAL_PRONOUNS_PER_1000 %s", normalized_personal_pronoun_proportion
        )
        self._add_feat_to_cas(
            cas,
            "Personal_pronouns_per_1k_tokens",
            NUM_FEATURE,
            normalized_personal_pronoun_proportion,
        )

        logger.debug(
            "Dependency length distribution per relation type\n%s",
            pp.pformat(registry.dependency_length_distribution_per_rel_type),
        )
        (
            avg_left_dep_len,
            avg_right_dep_len,
            avg_all_dep_len,
        ) = self._get_dependency_lengths_across_all_rels_in_doc(
            registry.dependency_length_distribution_per_rel_type
        )

        logger.debug("average dependency length leftward %s", avg_left_dep_len)
        self._add_feat_to_cas(
            cas, "Average_Dependency_Length_Left", NUM_FEATURE, avg_left_dep_len
        )

        logger.debug("average dependency length rightward %s", avg_right_dep_len)
        self._add_feat_to_cas(
            cas, "Average_Dependency_Length_Right", NUM_FEATURE, avg_right_dep_len
        )

        logger.debug("average dependency length all %s", avg_all_dep_len)
        self._add_feat_to_cas(
            cas, "Average_Dependency_Length_All", NUM_FEATURE, avg_all_dep_len
        )

        avg_max_dep_len = round(
            float(sum(registry.max_dep_lengths) / len(registry.max_dep_lengths)), 2
        )

        logger.debug(
            "average max dependency length all %s based on %s",
            str(avg_max_dep_len),
            str(registry.max_dep_lengths),
        )
        self._add_feat_to_cas(
            cas, "Average_Maximal_Dependency_Length", NUM_FEATURE, avg_max_dep_len
        )

        logger.debug("sent lengths %s", registry.sent_lengths)
        avg_sent_len = round(
            float(sum(registry.sent_lengths)) / len(registry.sent_lengths), 2
        )
        self._add_feat_to_cas(cas, "Average_Sentence_Length", NUM_FEATURE, avg_sent_len)

        logger.debug("tree_depths %s", registry.tree_depths)
        avg_tree_depth = round(
            float(sum(registry.tree_depths)) / len(registry.tree_depths), 2
        )
        self._add_feat_to_cas(cas, "Average_Tree_Depth", NUM_FEATURE, avg_tree_depth)

        ###
        assert len(registry.sent_lengths) == len(registry.finite_verb_counts)
        no_fin_verb_count = registry.finite_verb_counts.count(0)
        proportion_s_without_fin_verb = round(
            float(no_fin_verb_count) / len(registry.sent_lengths), 2
        )
        logger.debug(
            "Proportion_S_without_finite_verb %s", proportion_s_without_fin_verb
        )
        self._add_feat_to_cas(
            cas,
            "Proportion_S_without_finite_verb",
            NUM_FEATURE,
            proportion_s_without_fin_verb,
        )

        ###

        logger.debug("finite_verb_counts %s", registry.finite_verb_counts)
        try:
            avg_finite_verbs = round(
                float(sum(registry.finite_verb_counts))
                / len(registry.finite_verb_counts),
                2,
            )
        except:
            avg_finite_verbs = 0
        self._add_feat_to_cas(
            cas, "Average_Number_Of_Finite_Verbs", NUM_FEATURE, avg_finite_verbs
        )

        ###

        logger.debug("total_verb_counts %s", registry.total_verb_counts)
        try:
            avg_verb_count = round(
                float(sum(registry.total_verb_counts))
                / len(registry.total_verb_counts),
                2,
            )
        except:
            avg_verb_count = 0
        self._add_feat_to_cas(
            cas, "Average_Number_Of_Verbs", NUM_FEATURE, avg_verb_count
        )

        ###

        try:
            proportion_modal_verbs_out_of_all_verbs = round(
                float(
                    sum(registry.modal_verb_counts) / sum(registry.total_verb_counts)
                ),
                2,
            )
        except:
            proportion_modal_verbs_out_of_all_verbs = 0.0

        logger.debug(
            "share of modal verbs %s",
            str(proportion_modal_verbs_out_of_all_verbs),
        )
        self._add_feat_to_cas(
            cas,
            "Proportion_of_modal_verbs_out_of_all_verbs",
            NUM_FEATURE,
            proportion_modal_verbs_out_of_all_verbs,
        )

        ###

        no_verb_count = registry.total_verb_counts.count(0)
        proportion_s_without_verb = round(
            float(no_verb_count) / len(registry.sent_lengths), 2
        )
        logger.debug("Proportion_S_without_verb %s", proportion_s_without_verb)
        self._add_feat_to_cas(
            cas, "Proportion_S_without_verb", NUM_FEATURE, proportion_s_without_verb
        )

        ###

        bracket_ctr = Counter(registry.verbal_bracket_cands)
        totcands = sum(bracket_ctr.values())
        if totcands == 0:
            proportion_of_missing_brackets = 0.00
            proportion_of_switched_brackets = 0.00
            proportion_of_standard_sequenced_brackets = 0.00
        else:
            proportion_of_missing_brackets = round(
                float(bracket_ctr[999] / totcands), 2
            )
            proportion_of_switched_brackets = round(
                float(bracket_ctr[-1] / totcands), 2
            )
            proportion_of_standard_sequenced_brackets = round(
                float((bracket_ctr[0] + bracket_ctr[1]) / totcands), 2
            )

        if bracket_ctr[0] > 0 or bracket_ctr[1] > 0:
            proportion_of_brackets_with_emtpy_midfields = round(
                float(bracket_ctr[0] / (bracket_ctr[0] + bracket_ctr[1])), 2
            )
        else:
            proportion_of_brackets_with_emtpy_midfields = 0.00

        logger.debug("Proportion_of_missing_brackets %s", proportion_of_missing_brackets)
        self._add_feat_to_cas(
            cas,
            "Proportion_of_missing_verbal_brackets",
            NUM_FEATURE,
            proportion_of_missing_brackets,
        )

        logger.debug(
            "Proportion_of_switched_brackets %s", proportion_of_switched_brackets
        )
        self._add_feat_to_cas(
            cas,
            "Proportion_of_switched_brackets",
            NUM_FEATURE,
            proportion_of_switched_brackets,
        )

        logger.debug(
            "Proportion_of_canonical_brackets %s",
            proportion_of_standard_sequenced_brackets,
        )
        self._add_feat_to_cas(
            cas,
            "Proportion_of_canonical_brackets",
            NUM_FEATURE,
            proportion_of_standard_sequenced_brackets,
        )

        logger.debug(
            "Proportion_of_brackets_with_empty_midfields %s",
            proportion_of_brackets_with_emtpy_midfields,
        )
        self._add_feat_to_cas(
            cas,
            "Proportion_of_brackets_with_empty_midfields",
            NUM_FEATURE,
            proportion_of_brackets_with_emtpy_midfields,
        )

        ###

        sb4v_ctr = Counter(registry.position_of_subj_relative_to_vfin)

        try:
            share_of_s_vfin_inversions = round(
                float(sb4v_ctr[1] / (sb4v_ctr[1] + sb4v_ctr[-1])), 2
            )
        except:
            share_of_s_vfin_inversions = 0.0

        self._add_feat_to_cas(
            cas,
            "Proportion_of_Subj_Vfin_Inversions",
            NUM_FEATURE,
            share_of_s_vfin_inversions,
        )

        ###

        total_finite_verbs = sum(registry.finite_verb_counts)
        finite_verbs_with_subject = sb4v_ctr[1] + sb4v_ctr[-1]
        subjectless_finite_verbs = max(
            0,
            total_finite_verbs - min(finite_verbs_with_subject, total_finite_verbs),
        )

        if total_finite_verbs > 0:
            share_of_subjectless_finite_verbs = round(
                float(subjectless_finite_verbs / total_finite_verbs), 2
            )
        else:
            share_of_subjectless_finite_verbs = 0.0

        self._add_feat_to_cas(
            cas,
            "Proportion_of_subjectless_finite_verbs",
            NUM_FEATURE,
            share_of_subjectless_finite_verbs,
        )

        ###

        coord_between_V_ctr = Counter(registry.coordination_is_between_verbs)
        logger.debug("coordination_is_between_verbs %s", coord_between_V_ctr)
        try:
            share_of_verbal_coordinations = round(
                float(
                    coord_between_V_ctr[True]
                    / (coord_between_V_ctr[False] + coord_between_V_ctr[True])
                ),
                2,
            )
        except:
            share_of_verbal_coordinations = 0.0

        self._add_feat_to_cas(
            cas,
            "Proportion_of_coordination_between_verbs",
            NUM_FEATURE,
            share_of_verbal_coordinations,
        )

        ###

        logger.debug("lex_np_sizes %s", registry.lex_np_sizes)
        try:
            avg_lex_np_size = round(
                float(sum(registry.lex_np_sizes)) / len(registry.lex_np_sizes), 2
            )
        except:
            avg_lex_np_size = 0
        self._add_feat_to_cas(
            cas, "Average_Size_Of_Lexical_NP", NUM_FEATURE, avg_lex_np_size
        )

        ###

        return True

    def _add_feat_to_cas(self, cas, name, featpath, value):
        if name not in _SYNTAX_FEATURE_NAMES:
            raise ValueError(f"The feature '{name}' is missing in SYNTAX_FEATURES, which describes all features.")
        F = self.ts.get_type(featpath)
        feature = F(name=name, value=value)
        cas.add(feature)

    def _register_stuff(self, cas, registry: StuffRegistry, sent):
        udapi_doc = Document()
        logger.debug("registration for sent %s ", sent.get_covered_text())
        cas_in_str_form: str = cas_to_str(cas, sent)
        udapi_doc.from_conllu_string(cas_in_str_form)
        sct = 1

        for bundle in udapi_doc.bundles:
            tree = bundle.get_tree()

            self._annotate_distant_verbal_brackets(tree, cas)

            # Finite verbs are identifed by their xpos-tag
            # We're not looking at any info in the morphological feats
            registry.finite_verb_counts.append(
                self._count_nodes_with_specified_values_for_feat(
                    tree, "xpos", self.finite_verb_tags
                )
            )

            registry.rels_of_conjunctions += self._get_uses_of_conjunctions(
                self.default_conjunction, tree
            )

            registry.total_verb_counts.append(
                self._count_nodes_with_specified_values_for_feat(
                    tree, "xpos", self.verb_postags
                )
            )

            registry.modal_verb_counts.append(
                self._count_nodes_with_specified_values_for_feat(
                    tree, "xpos", self.modal_verb_postags
                )
            )

            relative_position_of_subj_and_verb = (
                self._check_position_of_subj_relative_to_vfin(
                    tree, self.finite_verb_tags, self.subject_labels
                )
            )
            registry.position_of_subj_relative_to_vfin.extend(
                [x for x in relative_position_of_subj_and_verb if not x == 0]
            )

            registry.subj_less_verbs.append(relative_position_of_subj_and_verb.count(0))

            registry.coordination_is_between_verbs.extend(
                self._check_verbal_coordination(
                    tree, self.verb_postags, self.conjunction_labels
                )
            )

            registry.verbal_bracket_cands.extend(
                self._check_verbal_bracket_configurations(
                    tree, self.finite_modal_verb_postags, self.nonfinite_verb_postags
                )
            )

            # registry.attributive_pronoun_counts.append(
            #   self._count_nodes_with_specified_values_for_feat(
            #       tree, "xpos", ["PPOSAT|PIAT|PDAT|PIDAT|PRELAT|PWAT"]
            #   )
            # )
            # registry.substituting_pronoun_counts.append(
            #   self._count_nodes_with_specified_values_for_feat(
            #       tree,
            #       "xpos",
            #       ["PPER|PRF|PIS|PPOS|PDS|PRELS|PWS"],  # leaving out PWAV!
            #   )
            # )

            registry.personal_pronoun_counts.append(
                self._count_nodes_with_specified_values_for_feat(
                    tree, "xpos", self.personal_and_reflexive_pronouns
                )
            )

            registry.adposition_counts.append(
                self._count_nodes_with_specified_values_for_feat(
                    tree, "xpos", self.adposition_postags
                )
            )
            registry.postposition_counts.append(
                self._count_nodes_with_specified_values_for_feat(
                    tree, "xpos", self.postposition_postags
                )
            )

            registry.preposition_counts.append(
                self._count_nodes_with_specified_values_for_feat(
                    tree, "xpos", self.preposition_postags
                )
            )

            registry.relative_pronoun_counts.append(
                self._count_nodes_with_specified_values_for_feat(
                    tree, "xpos", ["PRELAT|PRELS"]
                )
            )

            registry.subordinator_counts.append(
                self._count_nodes_with_specified_values_for_feat(
                    tree, "xpos", ["KOUI|KOUS"]
                )
            )

            registry.conjunction_counts.append(
                self._count_nodes_with_specified_values_for_feat(tree, "xpos", ["KON"])
            )

            registry.tree_depths.append(self._get_max_subtree_depth(tree))
            registry.sent_lengths.append(len(tree.descendants))
            registry.lex_np_sizes.extend(self._get_lex_np_sizes(tree))

            dep_counts_for_posclasses = (
                self._get_dep_counts_for_specified_classes_of_stts_tags(
                    tree,
                    {
                        "FINITE_VERBS_STTS_BROAD": FINITE_VERBS_STTS_BROAD,
                        "NONFINITE_VERBS_STTS_BROAD": NONFINITE_VERBS_STTS_BROAD,
                        "LEXICAL_NOUNS_STTS": TIGER_LEX_NOUN_POS,
                    },
                )
            )

            registry.dependents_count_distribution_per_verb_type = (
                self._merge_sentwise_counts_into_global_counts(
                    dep_counts_for_posclasses,
                    registry.dependents_count_distribution_per_verb_type,
                )
            )

            (sent_wise_dep_len_dist, dir_lens) = self._get_dep_dist(tree)
            logger.debug(
                "directed lengths for sentence %s: %s, %s left and %s right ",
                sct,
                dir_lens,
                len(dir_lens["l"]),
                len(dir_lens["r"]),
            )

            # TODO _get_max_dep_length
            registry.max_dep_lengths.append(self._get_max_dep_length(tree))

            registry.dependency_length_distribution_per_rel_type = (
                self._merge_sentwise_counts_into_global_counts(
                    sent_wise_dep_len_dist,
                    registry.dependency_length_distribution_per_rel_type,
                )
            )

    def _merge_sentwise_counts_into_global_counts(self, sentwise_dist, global_dist):
        for rel in sentwise_dist.keys():
            if rel not in global_dist:
                global_dist[rel] = Counter()
            global_dist[rel].update(sentwise_dist[rel])
        return global_dist

    def _get_average_from_counter(self, mycounter):
        """get average value from counter"""
        insts = 0
        totlen = 0
        for lng in mycounter:
            totlen += mycounter[lng] * lng
            insts += mycounter[lng]
        try:
            avg_dep_len = round(float(totlen / insts), 2)
        except:
            avg_dep_len = 0

        return avg_dep_len

    def _get_filtered_children(self, node, excluded_rels):
        return [
            tuple([child.form, child.deprel])
            for child in node.children
            if not child.deprel.lower() in excluded_rels
        ]

    def _get_dep_counts_for_specified_classes_of_stts_tags(
        self, node, dict_of_postypelists, excluded_rels=["punct", "--"]
    ):
        # print("On s %s " %node.print_subtree())
        list_of_postypelists = list(dict_of_postypelists.values())
        child_counts_per_type = {}
        for kee in dict_of_postypelists:
            child_counts_per_type[kee] = [0]
        for d in node.descendants:
            for kee in dict_of_postypelists:
                if d.xpos in dict_of_postypelists[kee]:
                    if kee not in child_counts_per_type:
                        child_counts_per_type[kee] = []
                    acceptable_child_count = self._get_filtered_children(
                        d, excluded_rels
                    )
                    child_counts_per_type[kee].append(len(acceptable_child_count))
        # print("child counts per type %s" %(str(child_counts_per_type)))
        return child_counts_per_type

    # def get_dependency_lengths_across_all_rels_in_doc(counts_per_rel):
    def _get_dependency_lengths_across_all_rels_in_doc(
        self, counts_per_rel: Dict
    ) -> Tuple:
        """
        Merge the information from individual counters per relation type.
        Do this once for each dependency direction and then do this for absolute values.
        Returns three average dependency length values.
        """
        leftward = Counter()
        rightward = Counter()
        for rel in counts_per_rel.keys():
            ctr = counts_per_rel[rel]
            for kee in ctr.keys():
                if kee < 0:
                    if not abs(kee) in leftward:
                        leftward[abs(kee)] = 0
                    leftward[abs(kee)] += ctr[kee]
                elif kee > 0:
                    # rightward.update({kee: ctr[kee]})
                    if not kee in rightward:
                        rightward[kee] = 0
                    rightward[kee] += ctr[kee]
                else:
                    continue

        anydir = leftward + rightward

        avg_left = self._get_average_from_counter(leftward)
        avg_right = self._get_average_from_counter(rightward)
        avg_all = self._get_average_from_counter(anydir)
        return (avg_left, avg_right, avg_all)

    def _get_max_subtree_depth(self, node: Node) -> int:
        """Determine depth of the subtree rooted at the given node.
        This is counted as the number of edges to traverse from `node` to the root node.
        """
        return max([child._get_attr("depth") for child in node.descendants])

    def _count_nodes_with_specified_values_for_feat(
        self, node, featname, wanted_values
    ) -> int:
        """count nodes with specified values for a given feature; values are regex"""
        return len(
            set(
                [
                    child
                    for child in node.descendants
                    for wv in wanted_values
                    if re.match(wv, child._get_attr(featname))
                ]
            )
        )

    def _get_max_dep_length(self, node, excluded_rels=["root", "punct"]) -> int:
        """return the longest dependency length in the subtree rooted at the given node"""
        deplens = []
        for d in node.descendants:
            if d.deprel.lower() in excluded_rels:
                continue
            deplens.append(abs(d.ord - d.parent.ord))
        if len(deplens) > 0:
            return max(deplens)
        else:
            return 1
        # return max(max([ abs(d.ord - d.parent.ord) for d in node.descendants if d.deprel.lower() not in excluded_rels]),1)

    def _get_dep_dist(self, node, excluded_rels=["root"]) -> Tuple[Dict, Dict[str, List[int]]]:
        """Update the document-level distribution of dependency lenghts per dependency type by processing the nodes in the tree.
        Dep length is the difference between the indices of the head and the dependent. Deps adjacent to their heads have a dep length of |1| , etc.
        The values can be pos and neg: they're positive if the dependent is to the right of the head, and negative if it's the other way around.
        We're not merging the two cases by using absolute values!
        """
        dep_dist = {}
        all_lens = {"l": [], "r": []}
        for d in node.descendants:
            rel = d.deprel
            if rel.lower() in excluded_rels:
                continue
            cix = d.ord
            pix = d.parent.ord
            diff = cix - pix
            if diff < 0:
                all_lens["l"].append(abs(diff))
            elif diff > 0:
                all_lens["r"].append(diff)
            else:
                continue
            if not rel in dep_dist:
                dep_dist[rel] = Counter()
                # dep_dist[rel][diff]=0
            dep_dist[rel][diff] += 1
        return (dep_dist, all_lens)

    def _get_triples(self, node: Node, feats=["form", "upos"]) -> Generator:
        """Yields triples of the form: (head, dependency_rel, dep) where head and dep are tuples
        containing the attributes specified in the feats parameter.
        Default feats are "form" and "upos".
        """
        head = tuple(node.get_attrs(feats, stringify=False))
        for i in node.children:
            dep = tuple(i.get_attrs(feats, stringify=False))
            yield (head, i.deprel, dep)
            yield from self._get_triples(i, feats=feats)

    def _get_lex_np_sizes(
        self, tree: Node, lex_noun_pos_tags=TIGER_LEX_NOUN_POS
    ) -> List[int]:
        """get the number of tokens that make up the lexical noun phrases in the sentence/tree"""
        size_list = []
        for d in tree.descendants:
            if d.xpos in lex_noun_pos_tags:
                n_size = 1 + len(d.descendants)
                size_list.append(n_size)
        return size_list

    def _check_position_of_subj_relative_to_vfin(
        self,
        node: Node,
        finiteverbtags,
        subjlabels,
    ) -> List[int]:
        """
        For eachf finite verb in the sentence/tree determine the relative order of subject and finite verb.
        1 if subject follows verb; -1 if subject precedes verb; 0 if there is no subject for the finite verb in question.
        We return a list  because there can be multiple finite verbs in the sentence.

        Finiteness is being determined by fine-grained POS-Tag in a conllu tree

        The lists of pos tags for finite verbs and of subj relation labels may need to be adjusted per tagger/parser used.
        """
        position_of_s_relative_to_vfin = []
        for d in node.descendants:
            if d.xpos in finiteverbtags:
                for kid in d.children:
                    rel_pos = 0
                    if kid.deprel.upper() in subjlabels:
                        if kid.ord > d.ord:
                            rel_pos = 1
                        else:
                            rel_pos = -1
                    position_of_s_relative_to_vfin.append(rel_pos)
        return position_of_s_relative_to_vfin

    def _get_uses_of_conjunctions(self, curr_lemma: str, node: Node) -> Counter:
        """retrieve the rels of a particular conjunction"""
        conjrelctr = Counter()
        for d in node.descendants:
            logger.debug("d.lemma %s curr_lemma %s", d.lemma, curr_lemma)
            if re.match(re.escape(d.lemma), curr_lemma):
                conjrelctr[d.deprel] += 1

        return conjrelctr

    def _check_verbal_bracket_configurations(
        self,
        node: Node,
        finitemodeauxtags,
        nonfinitetags,
    ):
        """
        Check if modals and auxiliaries are part of verbal brackets with infinitives in RSK or not.
        We return
        999 if there is no bracket
        0 if there is a bracket and the midfield is empty (e.g. er hat gesagt, ...)
        1 if there is a bracket and the midfield is  not empty (e.g. er hat das gesagt)
        -1 if the non-finite verb is to the left of the finite form (e.g. Wollen kann man vieles.)
        Method assumes STTS POS tags.
        """
        bracket_candidates = []
        for d in node.descendants:
            if d.xpos in finitemodeauxtags:
                infdep = None
                for kid in d.children:
                    if kid.xpos in nonfinitetags:
                        infdep = kid
                if infdep is None:
                    pass
                    # bracket_candidates.append(999)
                else:
                    if infdep.ord > d.ord:
                        if infdep.ord - d.ord == 1:
                            bracket_candidates.append(0)
                        else:
                            bracket_candidates.append(1)
                    else:
                        bracket_candidates.append(-1)
        return bracket_candidates

    def _check_verbal_coordination(
        self,
        node: Node,
        verbtags,
        conjtags,
        coordinator_rel="cd",
        conjunct_rel="cj",
    ) -> List[bool]:
        """
        Check whether conjunctions coordinate verbal elements.
        Method assumes Tiger syntax.
        """
        coordination_is_between_verbs = []
        for concand in node.descendants:
            if concand.xpos in conjtags and concand.deprel == coordinator_rel:
                parent = concand.parent
                if not parent.xpos in verbtags:
                    coordination_is_between_verbs.append(False)
                else:
                    found_match = False
                    for child in concand.children:
                        if child.xpos in verbtags and child.deprel == conjunct_rel:
                            found_match = True
                    if found_match == True:
                        coordination_is_between_verbs.append(True)
                    else:
                        coordination_is_between_verbs.append(False)
        return coordination_is_between_verbs
