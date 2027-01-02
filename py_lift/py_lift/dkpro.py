T_ANOMALY      = 'de.tudarmstadt.ukp.dkpro.core.api.anomaly.type.SpellingAnomaly'
T_DEP          = "de.tudarmstadt.ukp.dkpro.core.api.syntax.type.dependency.Dependency"
T_LEMMA        = "de.tudarmstadt.ukp.dkpro.core.api.segmentation.type.Lemma"
T_MORPH        = "de.tudarmstadt.ukp.dkpro.core.api.lexmorph.type.morph.Morpheme"
T_MORPH_FEATURES = "de.tudarmstadt.ukp.dkpro.core.api.lexmorph.type.morph.MorphologicalFeatures"
T_NOUN_CHUNK   = "de.tudarmstadt.ukp.dkpro.core.api.syntax.type.chunk.NC"
T_PHONETIC     = "de.tudarmstadt.ukp.dkpro.core.api.phonetics.type.PhoneticTranscription"
T_POS          = "de.tudarmstadt.ukp.dkpro.core.api.lexmorph.type.pos.POS"
T_RWSE         = 'de.tudarmstadt.ukp.dkpro.core.api.anomaly.type.RWSE'
T_SENT         = "de.tudarmstadt.ukp.dkpro.core.api.segmentation.type.Sentence"
T_SUGGESTION   = 'de.tudarmstadt.ukp.dkpro.core.api.anomaly.type.SuggestedAction'
T_TOKEN        = "de.tudarmstadt.ukp.dkpro.core.api.segmentation.type.Token"

T_STRUCTURE    = 'org.lift.type.Structure'
T_FEATURE      = 'org.lift.type.FeatureAnnotationNumeric'
T_TREE         = 'org.lift.type.TreeStructure'
T_FREQUENCY    = 'org.lift.type.Frequency'
T_EASY_WORD    = 'org.lift.type.EasyWord'
T_ABSTRACTNESS = 'org.lift.type.AbstractnessConcreteness'
T_EVP_CEFR     = 'org.lift.type.EvpCefr'

# Custom / dakoda layers used by the stage-annotation integration.
# T_POS above is the STTS (fine) POS layer; T_UPOS is the Universal POS layer.
T_UPOS         = "custom.UniversalDependencies.POS"
T_TOPOFIELD    = "custom.syntaxdot.topofield"
T_UDEP         = "org.dakoda.syntax.UDependency"
T_STAGE        = "org.dakoda.Stage"
T_STAGED_VERB  = "org.dakoda.StagedVerb"
