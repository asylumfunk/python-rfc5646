"""
Test private-use sequences in complete and component-built language tags.
"""

from dataclasses import FrozenInstanceError
from operator import delitem
from operator import setitem
from string import ascii_letters
from string import digits
from subprocess import run
from sys import executable
from textwrap import dedent
from unittest import TestCase
from unittest.mock import patch

from rfc5646.language.common import LanguageCollection
from rfc5646.subtag import iana
from rfc5646.subtag.iana import GRANDFATHERED
from rfc5646.subtag.iana import LanguageTag
from rfc5646.subtag.iana import RegistryCollection
from rfc5646.subtag.private_use import PrivateUseCollection
from rfc5646.subtag.private_use import PrivateUseSubtag


class PrivateUseSubtagTests(TestCase):
    """
    Check private-use syntax and rendering independently of language tags.
    """

    def test_checks_every_ascii_character_at_each_permitted_position(self) -> None:
        """
        Vary one character at a time across all eight permitted lengths.
        """
        alphabet = ascii_letters + digits
        for length in range(1, 9):
            template = 'AbCd1234'[:length]
            for position in range(length):
                for character in map(chr, range(128)):
                    code = template[:position] + character + template[position + 1 :]
                    with self.subTest(code=code, position=position):
                        subtag = PrivateUseSubtag(code)
                        expected = character in alphabet
                        self.assertEqual(subtag.is_well_formed, expected)
                        self.assertEqual(subtag.is_valid, expected)
                        if expected:
                            self.assertEqual(str(subtag), code.lower())
                        self.assertEqual(subtag.code, code)

    def test_rejects_malformed_codes_in_isolation_and_in_sequences(self) -> None:
        """
        Reject invalid lengths, separators and non-ASCII lookalikes.
        """
        invalid_codes = (
            '',
            '123456789',
            'A' * 64,
            'a-b',
            'a b',
            'a\n',
            'K',
            'İ',
            'ı',
            'ſ',
            'café',
            'a٠b',
            '１',
        )
        for code in invalid_codes:
            codes = (
                'ok',
                code,
            )
            with self.subTest(code=code):
                subtag = PrivateUseSubtag(code)
                collection = PrivateUseCollection(codes)
                self.assertFalse(subtag.is_well_formed)
                self.assertFalse(subtag.is_valid)
                self.assertFalse(collection.is_well_formed)
                self.assertFalse(collection.is_valid)
                with self.assertRaises(ValueError):
                    str(subtag)
                with self.assertRaises(ValueError):
                    str(collection)
                self.assertEqual(collection[1].code, code)


class PrivateUseCollectionTests(TestCase):
    """
    Verify the read-only sequence and its canonical rendering.
    """

    def test_preserves_order_spelling_and_duplicates(self) -> None:
        """
        Snapshot the codes and lowercase only the rendered sequence.
        """
        codes = [
            'Ab',
            'x',
            'Ab',
            'aB',
        ]
        collection = PrivateUseCollection(codes)
        expected = tuple(PrivateUseSubtag(code) for code in codes)
        codes.clear()
        self.assertEqual(len(collection), 4)
        self.assertEqual(tuple(collection), expected)
        self.assertEqual(collection[-1], expected[-1])
        self.assertEqual(collection[1:3], expected[1:3])
        self.assertEqual(collection[::-1], expected[::-1])
        self.assertEqual(collection[::2], expected[::2])
        self.assertEqual(collection[2:2], ())
        self.assertEqual(collection.count(expected[0]), 2)
        self.assertEqual(collection.index(expected[0]), 0)
        with self.assertRaises(IndexError):
            collection[len(collection)]
        with self.assertRaises(IndexError):
            collection[-len(collection) - 1]
        self.assertTrue(collection.is_well_formed)
        self.assertTrue(collection.is_valid)
        self.assertEqual(str(collection), 'x-ab-x-ab-ab')

    def test_rejects_mutation_of_entries_and_sequence(self) -> None:
        """
        Prevent replacement, deletion and modification of individual codes.
        """
        codes = (
            'Ab',
            'Cd',
        )
        collection = PrivateUseCollection(codes)
        with self.assertRaises(TypeError):
            setitem(collection, 0, PrivateUseSubtag('new'))
        with self.assertRaises(TypeError):
            delitem(collection, 0)
        with self.assertRaises(FrozenInstanceError):
            setattr(collection[0], 'code', 'new')
        with self.assertRaises(FrozenInstanceError):
            setattr(collection, '_entries', ())
        self.assertEqual(tuple(entry.code for entry in collection), codes)

    def test_rejects_a_malformed_code_at_any_position(self) -> None:
        """
        Retain all entries for inspection even when one prevents rendering.
        """
        for position in range(3):
            codes = [
                'x',
                'Ab',
                '12345678',
            ]
            codes[position] = 'bad-code'
            with self.subTest(position=position):
                collection = PrivateUseCollection(codes)
                self.assertFalse(collection.is_well_formed)
                self.assertFalse(collection.is_valid)
                with self.assertRaises(ValueError):
                    str(collection)
                self.assertEqual([entry.code for entry in collection], codes)

    def test_empty_collection_omits_singleton(self) -> None:
        """
        Allow absent private use without rendering a bare singleton.
        """
        collection = PrivateUseCollection(())
        self.assertFalse(collection)
        self.assertTrue(collection.is_well_formed)
        self.assertTrue(collection.is_valid)
        self.assertEqual(str(collection), '')
        with self.assertRaises(IndexError):
            collection[0]


class PrivateUseLoadingTests(TestCase):
    """
    Check registry loading before other tests can populate the shared caches.
    """

    def _run_in_fresh_interpreter(self, program: str) -> None:
        """
        Isolate registry caches from the current test process.

        Args:
            program: Indented Python source containing the loading checks.
        """
        run(
            [
                executable,
                '-B',
                '-c',
                dedent(program),
            ],
            check=True,
        )

    def test_standalone_types_do_not_import_registry_or_tag_parser(self) -> None:
        """
        Validate and render original codes independently of registry modules.
        """
        self._run_in_fresh_interpreter(
            """
            import sys
            from rfc5646.subtag.private_use import PrivateUseCollection
            from rfc5646.subtag.private_use import PrivateUseSubtag

            code = PrivateUseSubtag('Latn')
            assert code.is_well_formed and code.is_valid
            assert str(code) == 'latn'
            codes = PrivateUseCollection('US-u-kn-t-de-x-US'.split('-'))
            assert codes.is_well_formed and codes.is_valid
            assert str(codes) == 'x-us-u-kn-t-de-x-us'
            assert not PrivateUseSubtag('one-two').is_valid
            assert 'rfc5646.subtag._registry' not in sys.modules
            assert 'rfc5646.subtag.iana' not in sys.modules
            assert 'rfc5646.subtag.extension' not in sys.modules
            """
        )

    def test_private_use_defers_registry_loading_until_core_validation(self) -> None:
        """
        Leave IANA and CLDR unloaded until a real language or extension needs them.
        """
        self._run_in_fresh_interpreter(
            """
            from rfc5646.subtag.iana import LanguageTag
            from rfc5646.subtag import _registry
            from rfc5646.subtag.extension import t
            from rfc5646.subtag.extension import u

            codes = 'Latn-US-u-kn-t-de'.split('-')
            for tag in (
                LanguageTag('X-Latn-US-u-kn-t-de'),
                LanguageTag(private_use=codes),
            ):
                original = tag.private_use
                assert tag.is_valid
                assert tag.language is None
                assert tag.script is None and tag.region is None
                assert not tag.variants and not tag.extensions
                assert str(tag) == 'x-latn-us-u-kn-t-de'
                tag.canonicalize = False
                assert str(tag) == 'x-latn-us-u-kn-t-de'
                assert tag.private_use is original
            assert not LanguageTag('x').is_valid
            assert not LanguageTag('x-123456789').is_valid

            mixed = LanguageTag('en-u-kn-x-t-de')
            assert str(mixed.private_use) == 'x-t-de'
            assert not LanguageTag('en-US').private_use
            assert _registry._load_bundled_registry.cache_info().currsize == 0
            assert u.allowed_keys.cache_info().currsize == 0
            assert t.allowed_keys.cache_info().currsize == 0

            assert mixed.is_valid
            assert _registry._load_bundled_registry.cache_info().currsize == 1
            assert u.allowed_keys.cache_info().currsize == 1
            assert t.allowed_keys.cache_info().currsize == 0
            assert LanguageTag('en-t-de-m0-names').is_valid
            assert t.allowed_keys.cache_info().currsize == 1
            """
        )


class PrivateUseTests(TestCase):
    """
    Exercise private-use construction, validation and rendering.
    """

    def test_mixed_tag_reuses_original_component_boundaries(self) -> None:
        """
        Parse the original spelling once across inspection and conventional output.
        """
        source = 'de-Latn-DE-1901-u-kn-X-Latn-DE-1901'
        with patch.object(iana, '_TAG_PATTERN', wraps=iana._TAG_PATTERN) as pattern:
            tag = LanguageTag(source, canonicalize=False)
            self.assertEqual(tag.private_use[0].code, 'Latn')
            self.assertIs(tag.language, iana.LANGUAGES['de'])
            self.assertEqual(str(tag), 'de-Latn-DE-1901-u-kn-x-latn-de-1901')
            pattern.fullmatch.assert_called_once_with(source.lower())

    def test_both_constructors_preserve_every_code_after_the_singleton(self) -> None:
        """
        Treat repeated singletons and apparent core or extension codes as data.
        """
        payloads = (
            '0',
            '12345678',
            'US',
            'x-Example',
            'X-x-X',
            'u-ca-gregory',
            'Latn-US-1901-t-de-DE-u-kn-u-kn',
        )
        for payload in payloads:
            codes = tuple(payload.split('-'))
            for language in (
                None,
                'en',
            ):
                if language is None:
                    prefix = ''
                else:
                    prefix = 'en-'
                tags = (
                    LanguageTag(f'{prefix}X-{payload}'),
                    LanguageTag(language=language, private_use=codes),
                )
                for tag in tags:
                    with self.subTest(language=language, payload=payload):
                        self.assertTrue(tag.is_valid)
                        if language is None:
                            self.assertIsNone(tag.language)
                        else:
                            self.assertIs(tag.language, iana.LANGUAGES[language])
                        self.assertIsNone(tag.script)
                        self.assertIsNone(tag.region)
                        self.assertFalse(tag.variants)
                        self.assertFalse(tag.extensions)
                        self.assertEqual(
                            tuple(item.code for item in tag.private_use), codes
                        )

    def test_registered_ranges_stay_separate_from_private_use(self) -> None:
        """
        Distinguish registered ranges from identical codes after the singleton.
        """
        codes = (
            'QAA',
            'qaBa',
            'qm',
        )
        tags = (
            LanguageTag('qaa-Qaba-QM-x-QAA-qaBa-qm'),
            LanguageTag(language='qaa', script='Qaba', region='QM', private_use=codes),
        )
        for tag in tags:
            self.assertTrue(tag.is_valid)
            self.assertIs(tag.language, iana.LANGUAGES['qaa'])
            self.assertEqual(tag.script.code, 'Qaba')
            self.assertEqual(tag.region.code, 'QM')
            self.assertEqual(tuple(item.code for item in tag.private_use), codes)

    def test_grandfathered_tags_have_no_private_use(self) -> None:
        """
        Keep whole registrations intact in both constructor forms.
        """
        for code in GRANDFATHERED:
            with self.subTest(code=code):
                self.assertFalse(LanguageTag(code.upper()).private_use)
                self.assertFalse(LanguageTag(grandfathered=code).private_use)

    def test_rejects_malformed_sequences_with_and_without_language(self) -> None:
        """
        Require a nonempty sequence of complete ASCII codes after the singleton.
        """
        sequences = (
            'x',
            'X-',
            'x--one',
            'x-one-',
            'X-one--two',
            'x-123456789',
            'x-a-123456789-b',
            'x-one_two',
            'x-one two',
            'x-K',
            'x-a-１',
        )
        for prefix in (
            '',
            'en-',
            'en-u-ca-gregory-',
        ):
            for sequence in sequences:
                source = prefix + sequence
                with self.subTest(source=source):
                    self.assertFalse(LanguageTag(source).is_valid)

    def test_empty_argument_omits_private_use(self) -> None:
        """
        An empty sequence supplies neither a singleton nor a standalone tag.
        """
        tag = LanguageTag(language='en', private_use=())
        self.assertTrue(tag.is_valid)
        self.assertFalse(tag.private_use)
        self.assertFalse(LanguageTag(private_use=()).is_valid)
        with self.assertRaises(TypeError):
            LanguageTag('en-x-one', private_use=())

    def test_other_arguments_cannot_supply_private_use(self) -> None:
        """
        Reject misplaced singletons even when joining fields produces a valid tag.
        """
        variants = (
            'x',
            'one',
        )
        singleton = (('x', 'one'),)
        embedded = (('u', 'ca-gregory-x-one'),)
        tags = (
            LanguageTag(language='x-one'),
            LanguageTag(language='en-x-one'),
            LanguageTag(language='en', extlang='x-one'),
            LanguageTag(language='en', script='Latn-x-one'),
            LanguageTag(language='en', region='US-x-one'),
            LanguageTag(language='en', variants=variants),
            LanguageTag(language='en', extensions=singleton),
            LanguageTag(language='en', extensions=embedded),
            LanguageTag(grandfathered='en-x-one'),
        )
        for index, tag in enumerate(tags):
            with self.subTest(index=index):
                self.assertFalse(tag.is_valid)
                self.assertFalse(tag.private_use)

    def test_explicit_codes_survive_invalid_neighboring_components(self) -> None:
        """
        Inspect only the supplied private-use codes when another field is invalid.
        """
        codes = (
            'Two',
            'x',
        )
        tags = (
            LanguageTag(language='en-x-one', private_use=codes),
            LanguageTag(language='en', region='US-x-one', private_use=codes),
            LanguageTag(script='Latn', private_use=codes),
            LanguageTag(grandfathered='i-klingon', private_use=codes),
        )
        for tag in tags:
            self.assertFalse(tag.is_valid)
            self.assertTrue(tag.private_use.is_valid)
            self.assertEqual(tuple(item.code for item in tag.private_use), codes)

    def test_exposes_original_codes_after_the_first_singleton(self) -> None:
        """
        Keep region and extension lookalikes in the cached private-use sequence.
        """
        tag = LanguageTag('en-Latn-X-US-u-ca-gregory-x-US')
        codes = (
            'US',
            'u',
            'ca',
            'gregory',
            'x',
            'US',
        )
        original = tag.private_use
        self.assertIsInstance(original, PrivateUseCollection)
        self.assertIsNone(tag.region)
        self.assertFalse(tag.extensions)
        self.assertEqual(str(tag), 'en-x-us-u-ca-gregory-x-us')
        tag.canonicalize = False
        self.assertEqual(str(tag), 'en-Latn-x-us-u-ca-gregory-x-us')
        self.assertIs(tag.private_use, original)
        self.assertEqual(tuple(entry.code for entry in original), codes)
        with self.assertRaises(AttributeError):
            setattr(tag, 'private_use', PrivateUseCollection(()))

    def test_absent_private_use_returns_an_empty_collection(self) -> None:
        """
        Keep registered private-use ranges and extensions separate.
        """
        tags = (
            LanguageTag('qaa-Qaba-QM'),
            LanguageTag('en-u-ca-gregory'),
            LanguageTag('i-klingon'),
            LanguageTag(language='en'),
        )
        for tag in tags:
            self.assertEqual(tag.private_use, PrivateUseCollection(()))

    def test_snapshots_explicit_codes_before_first_access(self) -> None:
        """
        Keep supplied codes independent of later changes to the input list.
        """
        codes = [
            'Ab',
            'Ab',
        ]
        tag = LanguageTag(language='en', region='BU', private_use=codes)
        codes.clear()
        self.assertEqual(tag.private_use[0].code, 'Ab')
        self.assertEqual(str(tag), 'en-MM-x-ab-ab')

    def test_private_use_only_skips_registry_lookups(self) -> None:
        """
        Inspect, validate and render either constructor form without IANA or ISO.
        """
        codes = (
            'x',
            'Example',
        )
        with (
            patch.object(RegistryCollection, '__getitem__', side_effect=AssertionError),
            patch.object(LanguageCollection, '__getitem__', side_effect=AssertionError),
        ):
            tags = (
                LanguageTag('X-x-Example'),
                LanguageTag(private_use=codes),
            )
            for tag in tags:
                self.assertTrue(tag.is_valid)
                self.assertEqual(tuple(entry.code for entry in tag.private_use), codes)
                self.assertIsNone(tag.language)
                self.assertIsNone(tag.script)
                self.assertIsNone(tag.region)
                self.assertFalse(tag.variants)
                self.assertEqual(str(tag), 'x-x-example')
            self.assertFalse(LanguageTag('x').is_valid)
            self.assertFalse(LanguageTag('x-123456789').is_valid)

    def test_mixed_tag_private_use_access_skips_registry_lookups(self) -> None:
        """
        Inspect the cached suffix without resolving the core or extensions.
        """
        codes = (
            't',
            'DE',
        )
        extensions = (('u', 'kn'),)
        with patch.object(
            RegistryCollection, '__getitem__', side_effect=AssertionError
        ):
            tags = (
                LanguageTag('en-Latn-US-u-kn-x-t-DE'),
                LanguageTag(
                    language='en',
                    script='Latn',
                    region='US',
                    extensions=extensions,
                    private_use=codes,
                ),
            )
            for tag in tags:
                original = tag.private_use
                self.assertTrue(original.is_valid)
                self.assertEqual(str(original), 'x-t-de')
                self.assertIs(tag.private_use, original)
                self.assertIs(tag.private_use[1], original[1])

    def test_renders_private_use_only_in_lowercase(self) -> None:
        """
        Lowercase a private-use-only tag in both rendering modes.
        """
        tag = LanguageTag('x-EXAMPLE')
        self.assertTrue(tag.is_valid)
        self.assertEqual(str(tag), 'x-example')
        tag.canonicalize = False
        self.assertEqual(str(tag), 'x-example')

    def test_constructs_private_use_only_from_codes(self) -> None:
        """
        Supply the introducing singleton when constructing a tag from codes.
        """
        codes = [
            'EXAMPLE',
        ]
        self.assertEqual(str(LanguageTag(private_use=codes)), 'x-example')

    def test_rejects_missing_private_use_code(self) -> None:
        """
        Reject an introducing singleton without a following code.
        """
        tag = LanguageTag('en-x')
        self.assertFalse(tag.is_valid)
        modes = (
            True,
            False,
        )
        for canonicalize in modes:
            tag.canonicalize = canonicalize
            with self.assertRaises(ValueError):
                str(tag)

    def test_preserves_malformed_explicit_codes(self) -> None:
        """
        Preserve the boundary of each explicit private-use argument.
        """
        malformed = (
            '',
            'one-two',
            '123456789',
            'K',
        )
        for code in malformed:
            codes = (
                'Before',
                code,
                'After',
            )
            for language in (
                None,
                'en',
            ):
                with self.subTest(language=language, code=code):
                    tag = LanguageTag(language=language, private_use=codes)
                    self.assertEqual(
                        tuple(item.code for item in tag.private_use), codes
                    )
                    self.assertFalse(tag.private_use.is_valid)
                    self.assertFalse(tag.is_valid)
                    with self.assertRaises(ValueError):
                        str(tag)


class PrivateUseRenderingTests(TestCase):
    """
    Verify that canonical transformations respect the private-use boundary.
    """

    def test_private_use_only_keeps_repeated_singletons_in_both_modes(self) -> None:
        """
        Lowercase only the rendered form, retaining every repeated code.
        """
        codes = (
            'X',
            'BU',
            'x',
            'bu',
        )
        for tag in (
            LanguageTag('X-X-BU-x-bu'),
            LanguageTag(private_use=codes),
        ):
            for canonicalize in (
                False,
                True,
            ):
                tag.canonicalize = canonicalize
                self.assertEqual(str(tag), 'x-x-bu-x-bu')
                self.assertEqual(str(tag.private_use), str(tag))
                self.assertEqual(tuple(item.code for item in tag.private_use), codes)

    def test_preferred_values_apply_only_before_private_use(self) -> None:
        """
        Replace language, extlang, region and variant codes only in the core.
        """
        cases = (
            ('ji-Hebr', 'yi'),
            ('zh-cmn-Hans', 'cmn-Hans'),
            ('en-BU', 'en-MM'),
            ('ja-Latn-hepburn-heploc', 'ja-Latn-hepburn-alalc97'),
        )
        suffix = 'X-JI-Hebr-zh-CMN-BU-heploc-BU'
        for conventional, canonical in cases:
            with self.subTest(core=conventional):
                tag = LanguageTag(f'{conventional}-{suffix}')
                original = tag.private_use
                expected = f'{canonical}-{suffix.lower()}'
                self.assertEqual(str(tag), expected)
                self.assertEqual(str(LanguageTag(expected)), expected)
                tag.canonicalize = False
                self.assertEqual(str(tag), f'{conventional}-{suffix.lower()}')
                self.assertIs(tag.private_use, original)
                self.assertEqual(
                    [item.code for item in original], suffix.split('-')[1:]
                )

    def test_extension_sorting_and_aliases_stop_at_private_use(self) -> None:
        """
        Sort extensions and resolve aliases without changing matching private codes.
        """
        extensions = (
            ('u', 'KN-TRUE-ca-islamicc'),
            ('t', 'DE'),
        )
        payload = 'U-KN-TRUE-ca-islamicc-t-DE-X-DE'
        source = f'EN-Latn-u-KN-TRUE-ca-islamicc-t-DE-X-{payload}'
        for canonicalize, prefix in (
            (True, 'en-t-de-u-ca-islamic-civil-kn'),
            (False, 'en-Latn-u-kn-true-ca-islamicc-t-de'),
        ):
            with self.subTest(canonicalize=canonicalize):
                tags = (
                    LanguageTag(source, canonicalize=canonicalize),
                    LanguageTag(
                        language='EN',
                        script='Latn',
                        extensions=extensions,
                        private_use=payload.split('-'),
                        canonicalize=canonicalize,
                    ),
                )
                for tag in tags:
                    self.assertEqual(str(tag), f'{prefix}-x-{payload.lower()}')
                    self.assertEqual(str(tag.private_use), f'x-{payload.lower()}')
                    self.assertEqual(
                        [item.code for item in tag.private_use], payload.split('-')
                    )

    def test_whole_tag_replacement_uses_the_replacement_private_use(self) -> None:
        """
        Render a replacement suffix or private-use-only target without caching it
        on the original tag.
        """
        for target in (
            'en-X-New-X-New',
            'X-New-X-New',
        ):
            replacements = {
                'sr-rs': iana.RedundantTag('sr-RS', (), None, preferred_value=target),
            }
            with (
                self.subTest(target=target),
                patch.object(iana, 'REDUNDANT', replacements),
            ):
                tag = LanguageTag('sr-RS')
                original = tag.private_use
                self.assertEqual(str(tag), target.lower())
                self.assertIs(tag.private_use, original)
                self.assertFalse(original)
                tag.canonicalize = False
                self.assertEqual(str(tag), 'sr-RS')

    def test_rejects_invalid_private_use_only_replacements(self) -> None:
        """
        Validate a preferred private-use tag before rendering its collection.
        """
        for target in (
            'x',
            'X-one--two',
            'x-123456789',
        ):
            replacements = {
                'sr-rs': iana.RedundantTag('sr-RS', (), None, preferred_value=target),
            }
            with (
                self.subTest(target=target),
                patch.object(iana, 'REDUNDANT', replacements),
            ):
                tag = LanguageTag('sr-RS')
                with self.assertRaises(ValueError):
                    str(tag)
                tag.canonicalize = False
                self.assertEqual(str(tag), 'sr-RS')

    def test_invalid_components_prevent_rendering_in_both_modes(self) -> None:
        """
        Reject invalid private use and invalid cores even with a valid suffix.
        """
        for source in (
            'x-123456789',
            'en-x-one--two',
            'en-rozaj-x-rozaj',
            'en-u-ca-unknown-x-ca-gregory',
        ):
            for canonicalize in (
                True,
                False,
            ):
                with self.subTest(source=source, canonicalize=canonicalize):
                    tag = LanguageTag(source, canonicalize=canonicalize)
                    with self.assertRaises(ValueError):
                        str(tag)
