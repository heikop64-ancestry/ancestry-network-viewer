"""Local licensing must stay readable, accurate and separate from user data."""
from legal_info import (APP_DIRECTORY, LegalInformationDialog, load_legal_metadata,
                        provider_html, project_license_html)
from test_relationship_view import window


def test_distributed_mit_license_matches_visible_holder_and_is_complete():
    metadata = load_legal_metadata(APP_DIRECTORY / 'legal_metadata.json')
    info = metadata['project_license']
    assert info == {'spdx_id': 'MIT', 'copyright_holder': 'Heiko Plaas', 'copyright_years': '2026'}
    text = (APP_DIRECTORY / 'LICENSE').read_text(encoding='utf-8')
    assert text.startswith('MIT License\n\nCopyright (c) 2026 Heiko Plaas <heikop64@googlemail.com>')
    assert 'to use, copy, modify, merge, publish, distribute, sublicense, and/or sell' in text
    assert 'copies or substantial portions of the Software.' in text
    assert text.rstrip().endswith('SOFTWARE.')
    assert 'WITHOUT WARRANTY OF ANY KIND' in text
    assert 'Apache' not in text and 'NOTICE' not in text


def test_missing_or_malformed_metadata_and_missing_license_stay_visible(tmp_path):
    metadata = load_legal_metadata(tmp_path / 'missing.json')
    assert 'Entwurf' in provider_html(metadata)
    assert 'noch nicht festgelegt' in project_license_html(metadata, tmp_path)
    bad = tmp_path / 'bad.json'
    bad.write_text('{broken', encoding='utf-8')
    assert load_legal_metadata(bad) == metadata
    metadata['project_license']['spdx_id'] = 'MIT'
    assert 'Die Datei LICENSE fehlt noch' in project_license_html(metadata, tmp_path)
    assert 'Die Datei NOTICE fehlt noch' not in project_license_html(metadata, tmp_path)


def test_provider_and_license_values_are_escaped_without_guessing_address(tmp_path):
    metadata = load_legal_metadata(APP_DIRECTORY / 'legal_metadata.json')
    assert not metadata['provider']['address_lines']
    assert not metadata['provider']['country']
    metadata['provider']['name'] = '<script>private</script>'
    metadata['project_license']['copyright_holder'] = '<b>private</b>'
    (tmp_path / 'LICENSE').write_text('<script>license</script>', encoding='utf-8')
    rendered = provider_html(metadata) + project_license_html(metadata, tmp_path)
    assert '<script>' not in rendered and '&lt;script&gt;' in rendered
    assert '<b>private</b>' not in rendered and '&lt;b&gt;private&lt;/b&gt;' in rendered


def test_menu_opens_offline_license_and_live_language_switch_preserves_data(window):
    w = window
    w.legal_action.trigger()
    dialog = w.legal_dialog
    assert isinstance(dialog, LegalInformationDialog) and dialog.isVisible()
    assert 'Heiko Plaas' in dialog.pages[0].toPlainText()
    assert 'heikop64@googlemail.com' in dialog.pages[0].toPlainText()
    assert 'Entwurf' in dialog.pages[0].toPlainText()  # No invented postal address.
    german = dialog.pages[1].toPlainText()
    assert 'MIT License' in german and 'wesentlichen Teilen' in german
    assert 'Die Datei LICENSE fehlt' not in german and 'NOTICE fehlt' not in german
    original = load_legal_metadata(APP_DIRECTORY / 'legal_metadata.json')
    dialog.tabs.setCurrentIndex(1)
    w._set_language('en', persist=False)
    assert dialog.tabs.currentIndex() == 1
    assert dialog.windowTitle() == 'Legal notice and licenses'
    english = dialog.pages[1].toPlainText()
    assert 'substantial portions' in english and 'mandatory on-screen attribution' in english
    assert 'Heiko Plaas' in english
    for text in (german, english):
        assert 'THE SOFTWARE IS PROVIDED "AS IS"' in text
    assert load_legal_metadata(APP_DIRECTORY / 'legal_metadata.json') == original
    w.legal_action.trigger()
    assert w.legal_dialog is dialog
    assert all(component in dialog.pages[2].toPlainText() for component in ('Python', 'PySide6', 'Graphviz'))
    dialog.close()


def test_help_modes_explain_mit_and_separate_third_party_and_genealogy_data():
    from help_content import EASY, COMPLEX
    from help_content_en import EASY_EN, COMPLEX_EN
    for text in (EASY, COMPLEX):
        assert 'MIT-Lizenz' in text and 'Heiko Plaas' in text
        assert 'private Projekte' in text and 'Drittkomponenten' in text
    for text in (EASY_EN, COMPLEX_EN):
        assert 'MIT License' in text and 'Heiko Plaas' in text
        assert 'private projects' in text and 'third-party' in text
