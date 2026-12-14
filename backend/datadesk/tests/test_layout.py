"""S2 acceptance: the shared page shell and the assets it pulls in."""
import re
import shutil
import subprocess

import pytest
from django.conf import settings
from django.test import Client, RequestFactory, override_settings
from django.template.loader import render_to_string

from datadesk.tests.helpers import UNHASHED_STATIC_STORAGES

VENDOR_ASSETS = (
    "datadesk/vendor/htmx.min.js",
    "datadesk/vendor/alpine.min.js",
    "datadesk/vendor/tabulator.min.js",
    "datadesk/vendor/tabulator.min.css",
)


@pytest.fixture
def base_html(reload_urlconf) -> str:
    """Renders ``base.html`` with the app mounted and a real request."""
    with override_settings(
        DATADESK_ENABLED=True, STORAGES=UNHASHED_STATIC_STORAGES
    ):
        reload_urlconf()
        request = RequestFactory().get("/datadesk/")
        return render_to_string("datadesk/base.html", request=request)


class TestBaseLayout:
    """The layout every DataDesk screen is built on."""

    def test_renders_the_topbar_with_the_brand(self, base_html: str) -> None:
        assert 'class="dd-topbar"' in base_html
        assert "dd-brand" in base_html

    def test_links_the_vendored_assets(self, base_html: str) -> None:
        for asset in VENDOR_ASSETS:
            assert asset in base_html

    def test_links_the_datadesk_stylesheet(self, base_html: str) -> None:
        assert "datadesk/datadesk.css" in base_html

    def test_body_carries_the_csrf_header_for_htmx(self, base_html: str) -> None:
        match = re.search(r'"X-CSRFToken": "([^"]*)"', base_html)

        assert match is not None
        assert len(match.group(1)) == 64


class TestDashboardOnTheBaseLayout:
    """``dashboard.html`` extends the shell instead of duplicating it."""

    @pytest.mark.django_db
    def test_dashboard_renders_inside_the_shell(
        self, reload_urlconf, django_user_model
    ) -> None:
        django_user_model.objects.create_user(
            username="curator", password="s3cret-pass", is_staff=True
        )
        with override_settings(
            DATADESK_ENABLED=True, STORAGES=UNHASHED_STATIC_STORAGES
        ):
            reload_urlconf()
            client = Client()
            client.login(username="curator", password="s3cret-pass")
            response = client.get("/datadesk/")

        content = response.content.decode()
        assert response.status_code == 200
        assert 'class="dd-topbar"' in content
        assert "dd-main" in content
        assert "<b>Dashboard</b>" in content


class TestOneButtonInk:
    """v2: the primary action is navy on every screen, and green is not a button.

    The prices and research screens were the only two painting their actions green
    while the workspace's own commit button — the action of the whole app — is the
    navy one. Green stays for what it means everywhere else: a state.
    """

    def stylesheet(self) -> str:
        path = settings.BASE_DIR / "datadesk" / "static" / "datadesk"
        return (path / "datadesk.css").read_text(encoding="utf-8")

    def test_there_is_no_primary_button_class_left(self) -> None:
        assert ".dd-btn-primary" not in self.stylesheet()

    def test_the_two_screens_use_the_navy_button(self) -> None:
        templates = settings.BASE_DIR / "datadesk" / "templates" / "datadesk"

        for name in ("research.html", "prices.html"):
            content = (templates / name).read_text(encoding="utf-8")
            assert "dd-btn dd-btn-dark" in content, name
            assert "dd-btn-primary" not in content, name

    def test_the_batch_row_has_a_line_of_its_own(self) -> None:
        """The button used to touch the box: a hairline and 16px give it its row."""
        templates = settings.BASE_DIR / "datadesk" / "templates" / "datadesk"
        content = (templates / "research.html").read_text(encoding="utf-8")

        assert 'class="dd-batch-actions"' in content
        rule = self.stylesheet().split(".dd-batch-actions {", 1)[1].split("}", 1)[0]
        assert "border-top: 1px solid var(--dd-line)" in rule
        assert "margin-top: var(--dd-s4)" in rule


class TestTheTopbar:
    """The bar has two sizes and no more: the brand and everything else.

    It used to carry three — the brand at 14, the language and the user at 12 and
    a bordered `.dd-btn` for "Sign out" at 13 with a 32px box — so the right side
    was taller and busier than the rest of a 52px strip (2026-12-01).
    """

    @pytest.fixture
    def topbar_html(self, mounted, django_user_model) -> str:
        """`base.html` rendered for a signed-in user, who is what fills the bar."""
        django_user_model.objects.create_user(
            username="curator", password="s3cret-pass", is_staff=True
        )
        return self.__render()

    @staticmethod
    def __render() -> str:
        from django.contrib.auth import get_user_model

        request = RequestFactory().get("/datadesk/")
        request.user = get_user_model().objects.get(username="curator")
        with override_settings(
            DATADESK_ENABLED=True, STORAGES=UNHASHED_STATIC_STORAGES
        ):
            return render_to_string("datadesk/base.html", request=request)

    def stylesheet(self) -> str:
        path = settings.BASE_DIR / "datadesk" / "static" / "datadesk"
        return (path / "datadesk.css").read_text(encoding="utf-8")

    def rule(self, selector: str) -> str:
        return self.stylesheet().split(selector + " {", 1)[1].split("}", 1)[0]

    def test_the_brand_is_the_body_size(self) -> None:
        assert "font-size: var(--dd-text)" in self.rule(".dd-brand")

    def test_the_path_and_the_screen_share_the_bar_size(self) -> None:
        """One size for the whole path; the screen is bolder and white, not bigger."""
        assert "font-size: var(--dd-text-lg)" in self.rule(".dd-crumbs")

    def test_the_utilities_are_the_small_size(self) -> None:
        for selector in (".dd-topbar-right", ".dd-topbar-link"):
            assert "font-size: var(--dd-text-xs)" in self.rule(selector)

    def test_the_sign_out_is_a_link_and_not_a_button(self, topbar_html: str) -> None:
        """A bordered button in the bar was the third size; a link is a link."""
        assert 'class="dd-topbar-link"' in topbar_html
        header = topbar_html.split('class="dd-topbar"')[1].split("</header>")[0]

        assert "dd-btn" not in header

    def test_the_bar_declares_one_size_for_everything(self) -> None:
        """The path, the current screen and the separator are the bar's size.

        The current screen is told apart by colour and weight; a bigger word in
        the middle of the bar read as a second title.
        """
        for selector in (".dd-crumb-sep", ".dd-crumbs b"):
            assert "font-size" not in self.rule(selector)


class TestTheRefusedCellMark:
    """The ring is painted inside the cell, so the next row covered its bottom.

    A paint-order bug cannot be proven by a test — it is verified by eye on a
    series with more than one stamp. What this pins is the reason the rule
    carries a stacking hint, so a tidy-up pass does not delete the line that
    makes the mark visible.
    """

    def stylesheet(self) -> str:
        path = settings.BASE_DIR / "datadesk" / "static" / "datadesk"
        return (path / "datadesk.css").read_text(encoding="utf-8")

    def test_the_refused_cell_is_lifted_above_the_next_row(self) -> None:
        rule = self.stylesheet().split(".dd-cell-invalid {", 1)[1].split("}", 1)[0]

        assert "position: relative" in rule
        assert "z-index" in rule

    def test_the_ring_inside_a_refused_row_is_lifted_too(self) -> None:
        rule = self.stylesheet().split(".dd-row-error .dd-cell-invalid {", 1)[1]
        rule = rule.split("}", 1)[0]

        assert "z-index" in rule

class TestButtons:
    """A button that happens to be an <a> is still a button.

    Without the reset the browser underlines it and the label sits on the text
    baseline instead of the middle of the box, so the same-looking control was
    underlined and short on the dashboard and clean inside the workspace. The
    local patches S17 added hid the cause instead of fixing the class.
    """

    def stylesheet(self) -> str:
        path = settings.BASE_DIR / "datadesk" / "static" / "datadesk"
        return (path / "datadesk.css").read_text(encoding="utf-8")

    def rule(self, selector: str) -> str:
        return self.stylesheet().split(selector + " {", 1)[1].split("}", 1)[0]

    def test_the_button_class_removes_the_underline(self) -> None:
        assert "text-decoration: none" in self.rule(".dd-btn")

    def test_the_label_is_centred_in_the_box(self) -> None:
        rule = self.rule(".dd-btn")

        assert "display: inline-flex" in rule
        assert "align-items: center" in rule
        assert "justify-content: center" in rule

    def test_the_height_comes_from_the_class_not_from_a_variant(self) -> None:
        """Every button is the same height, including side by side.

        The height is fixed on the base class and does not depend on the
        variant's padding or on how long the label is: a ghost button next to a
        dark one cannot end up shorter.
        """
        assert "height: var(--dd-btn-height)" in self.rule(".dd-btn")
        assert "height" not in self.rule(".dd-btn-ghost")


class TestTheTypeScale:
    """One scale, in tokens, and nothing below 11 px.

    "The GUI feels dated" was, measured, a stylesheet where `--dd-base-size` was
    declared and then bypassed by fifty hardcoded sizes. These tests keep the
    scale from drifting back: a new screen can pick a token, not a number.
    """

    def stylesheet(self) -> str:
        path = settings.BASE_DIR / "datadesk" / "static" / "datadesk"
        return (path / "datadesk.css").read_text(encoding="utf-8")

    def tokens(self) -> dict[str, int]:
        pairs = re.findall(
            r"(--dd-text[a-z-]*|--dd-label):\s*(\d+)px;", self.stylesheet()
        )
        return {name: int(size) for name, size in pairs}

    def test_no_rule_writes_its_own_pixel_size(self) -> None:
        assert re.search(r"font-size:\s*\d", self.stylesheet()) is None

    def test_every_size_comes_from_a_token(self) -> None:
        used = set(re.findall(r"font-size:\s*var\((--dd-[a-z-]+)\)", self.stylesheet()))

        assert used
        assert used <= set(self.tokens())

    def test_nothing_is_below_eleven_pixels(self) -> None:
        assert min(self.tokens().values()) >= 11

    def test_the_body_uses_the_scale(self) -> None:
        assert "font: var(--dd-text) /" in self.stylesheet()


class TestTheWorkbenchFitsTheWindow:
    """S30's filter bar pushed the pagination below the fold.

    The grid used to carry `calc(100vh - 300px)`, a number tuned to a two-row
    filter bar. Adding five selects made the bar four rows and the footer ended
    up at 899px in a 900px window. The card is now a column as tall as the
    window and the grid takes what is left, so the number does not exist.
    """

    def stylesheet(self) -> str:
        path = settings.BASE_DIR / "datadesk" / "static" / "datadesk"
        return (path / "datadesk.css").read_text(encoding="utf-8")

    def rule(self, selector: str) -> str:
        return self.stylesheet().split(selector + " {", 1)[1].split("}", 1)[0]

    def test_the_page_is_a_column_as_tall_as_the_window(self) -> None:
        rule = self.rule(".dd-workbench-page")

        assert "display: flex" in rule
        assert "flex-direction: column" in rule
        assert "height: calc(100vh" in rule

    def test_the_grid_takes_what_the_filters_leave(self) -> None:
        rule = self.rule(".dd-workbench-page > #workbench")

        assert "flex: 1 1 auto" in rule
        assert "min-height" in rule

    def test_the_script_does_not_guess_the_height(self) -> None:
        path = settings.BASE_DIR / "datadesk" / "static" / "datadesk"
        script = (path / "workbench.js").read_text(encoding="utf-8")

        assert 'height: "100%"' in script
        assert 'height: "calc(100vh - 300px)"' not in script

    def test_a_hidden_element_is_hidden(self) -> None:
        """`.dd-active-filters { display: flex }` used to beat the attribute and
        leave an empty 17px strip even with no filters on."""
        stylesheet = self.stylesheet()

        assert re.search(r"\[hidden\]\s*\{[^}]*display:\s*none", stylesheet)


class TestTheS28Look:
    """The shelved polish: typeface, controls, motion, elevation, rhythm.

    Each of these is one decision that a later tidy-up could quietly undo —
    a system font back, the navy header back, a solid outline back — so each
    gets a line here.
    """

    def stylesheet(self) -> str:
        path = settings.BASE_DIR / "datadesk" / "static" / "datadesk"
        return (path / "datadesk.css").read_text(encoding="utf-8")

    def rule(self, selector: str) -> str:
        return self.stylesheet().split(selector + " {", 1)[1].split("}", 1)[0]

    def test_the_font_is_self_hosted_and_first_in_the_stack(self) -> None:
        assert '@font-face' in self.stylesheet()
        assert 'url("vendor/inter-latin-var.woff2")' in self.stylesheet()
        assert '"Inter", system-ui' in self.rule(":root")

    def test_the_grid_header_is_light_and_the_navy_stays_on_the_topbar(self) -> None:
        header = self.stylesheet().split(
            "#workbench .tabulator-header .tabulator-col,", 1
        )[1].split("}", 1)[0]

        assert "background: #f8f9fb" in header
        assert "var(--dd-navy)" not in header

    def test_focus_on_a_control_is_a_soft_ring(self) -> None:
        rule = self.rule(".dd-filter input,\n.dd-filter select")

        assert "height: var(--dd-input-height)" in rule
        focus = self.stylesheet().split(".dd-filter input:focus,", 1)[1].split("}", 1)[0]
        assert "outline: none" in focus
        assert "box-shadow: var(--dd-ring)" in focus

    def test_the_row_grew_to_thirty_eight(self) -> None:
        assert "--dd-row-height: 38px" in self.stylesheet()

    def test_an_empty_cell_says_so(self) -> None:
        assert ".tabulator-cell:empty::after" in self.stylesheet()

    def test_motion_can_be_turned_off(self) -> None:
        stylesheet = self.stylesheet()

        assert "--dd-ease: 120ms ease" in stylesheet
        assert "prefers-reduced-motion: reduce" in stylesheet


class TestThePicturePlate:
    """A stamp is shown on a plate, and the plate cannot be white.

    The files are RGBA with the piece cut out, so the screen paints the
    background. Most stamps have a white frame: against white the perforation
    — the edge of the piece — disappears and the stamp reads as a square.
    """

    def stylesheet(self) -> str:
        path = settings.BASE_DIR / "datadesk" / "static" / "datadesk"
        return (path / "datadesk.css").read_text(encoding="utf-8")

    def rule(self, selector: str) -> str:
        return self.stylesheet().split(selector + " {", 1)[1].split("}", 1)[0]

    def test_the_plate_is_a_token_and_not_white(self) -> None:
        plate = re.search(r"--dd-plate:\s*(#[0-9a-fA-F]{6});", self.stylesheet())

        assert plate is not None
        assert plate.group(1).lower() != "#ffffff"

    def test_both_sizes_use_the_same_plate(self) -> None:
        assert "background: var(--dd-plate)" in self.rule(".dd-preview-image")
        assert "background: var(--dd-plate)" in self.rule(".dd-thumb")

    def test_the_thumbnail_keeps_its_pixels(self) -> None:
        """A border would cost the 26px picture two of its pixels."""
        rule = self.rule(".dd-thumb")

        assert re.search(r"\n\s*border:", rule) is None
        assert "box-shadow: 0 0 0 1px var(--dd-plate-edge)" in rule


class TestTheResearchScreen:
    """R2's panel follows its mockup: a tick per row, on the app's own control."""

    def stylesheet(self) -> str:
        path = settings.BASE_DIR / "datadesk" / "static" / "datadesk"
        return (path / "datadesk.css").read_text(encoding="utf-8")

    def rule(self, selector: str) -> str:
        return self.stylesheet().split(selector + " {", 1)[1].split("}", 1)[0]

    def test_the_tick_wears_the_brand_colour(self) -> None:
        """A native checkbox is fine; the colour is what makes it ours."""
        rule = self.rule(".dd-check")

        assert "accent-color: var(--dd-navy)" in rule
        assert "cursor: pointer" in rule

    def test_the_money_of_a_stamp_is_right_aligned(self) -> None:
        assert "text-align: right" in self.rule(".dd-research-money")


class TestThePriceScreen:
    """The catalogue-price screen follows the mockup it was drawn from.

    Three things are what it is judged on: the pictures sit on the dark plate (a
    white stamp frame would vanish on white), the money boxes are right-aligned so
    two numbers line up the way a column of prices does, and the footer is the
    commit bar of every other screen.
    """

    def stylesheet(self) -> str:
        path = settings.BASE_DIR / "datadesk" / "static" / "datadesk"
        return (path / "datadesk.css").read_text(encoding="utf-8")

    def rule(self, selector: str) -> str:
        return self.stylesheet().split(selector + " {", 1)[1].split("}", 1)[0]

    def test_the_pictures_use_the_plate(self) -> None:
        assert "background: var(--dd-plate)" in self.rule(".dd-prices-picture")

    def test_the_money_is_right_aligned_and_tabular(self) -> None:
        rule = self.rule(".dd-price-input")

        assert "text-align: right" in rule
        assert "font-variant-numeric: tabular-nums" in rule

    def test_the_footer_is_the_commit_bar(self) -> None:
        assert (
            "background: var(--dd-commitbar-bg)" in self.rule(".dd-prices-foot")
        )

class TestTheDraftRow:
    """A stamp added to an open series is drawn as what it is: a draft.

    It has no id yet, so it cannot be marked like a stored row with pending
    changes — and its × removes it here instead of asking the server, which is
    why it stays available while the grid is locked.
    """

    def stylesheet(self) -> str:
        path = settings.BASE_DIR / "datadesk" / "static" / "datadesk"
        return (path / "datadesk.css").read_text(encoding="utf-8")

    def rule(self, selector: str) -> str:
        return self.stylesheet().split(selector + " {", 1)[1].split("}", 1)[0]

    def test_a_draft_row_has_a_spine_of_its_own(self) -> None:
        assert "inset 2px 0 0 var(--dd-amber)" in self.rule(".dd-row-new")

    def test_a_draft_can_be_removed_with_the_change_set_open(self) -> None:
        locked = self.rule(".dd-grid-locked .dd-stamp-delete")
        draft = self.rule(".dd-grid-locked .dd-row-new .dd-stamp-delete")

        assert "opacity: 0.4" in locked
        assert "opacity: 1" in draft


class TestOneControlLook:
    """A control looks the same wherever it lives.

    The look used to be scoped to `.dd-field`, so the same `.dd-input` outside a
    label rendered as a raw browser input — which is what the preview pane's
    colour field and description textarea did, next to a strip of styled fields
    (S37).
    """

    def stylesheet(self) -> str:
        path = settings.BASE_DIR / "datadesk" / "static" / "datadesk"
        return (path / "datadesk.css").read_text(encoding="utf-8")

    def rule(self, selector: str) -> str:
        return self.stylesheet().split(selector + " {", 1)[1].split("}", 1)[0]

    def test_the_look_is_not_scoped_to_a_label(self) -> None:
        stylesheet = self.stylesheet()

        assert "\n.dd-input {" in stylesheet
        assert "\n.dd-field .dd-input {" not in stylesheet

    def test_the_base_carries_the_controls_geometry(self) -> None:
        rule = self.rule(".dd-input")

        assert "min-height: var(--dd-input-height)" in rule
        assert "border-radius: var(--dd-radius)" in rule
        assert "font-size: var(--dd-text-sm)" in rule

    def test_a_textarea_is_not_a_box_of_one_line(self) -> None:
        assert "padding: var(--dd-s1) var(--dd-s2)" in self.rule("textarea.dd-input")


class TestDeletingKeepsItsPlace:
    """Deleting a series must not throw the user back to the first page.

    The workbench used `setData()`, which resets remote pagination to page 1; the
    workspace sent the user to the unfiltered list. Both now stay where the user
    was (2026-12-14).
    """

    def script(self, name: str) -> str:
        path = settings.BASE_DIR / "datadesk" / "static" / "datadesk"
        return (path / name).read_text(encoding="utf-8")

    def test_the_grid_reloads_the_page_it_was_on(self) -> None:
        script = self.script("workbench.js")
        delete = script.split("const sendDelete", 1)[1].split(
            "confirmButton.addEventListener", 1
        )[0]

        assert "table.setPage(page)" in delete
        assert "table.setData()" not in delete

    def test_the_workspace_walks_to_the_next_series(self) -> None:
        script = self.script("issue_workspace.js")
        confirm = script.split("const confirmDelete", 1)[1].split(
            "deleteButton.addEventListener", 1
        )[0]

        assert 'getElementById("nav-next")' in confirm
        assert 'getElementById("nav-previous")' in confirm
        assert "config.issuesUrl" in confirm
        assert "window.location.assign(config.issuesUrl)" not in confirm


class TestTheScriptsParse:
    """A syntax error in one script silences every page that loads it.

    That is what happened to the batch form: a broken `research.js` let the form
    submit natively, reloading the page and wiping the list (2026-12-14).
    """

    def test_every_script_parses(self) -> None:
        node = shutil.which("node")
        if node is None:
            pytest.skip("node is not installed")

        root = settings.BASE_DIR / "datadesk" / "static" / "datadesk"
        for script in sorted(root.glob("*.js")):
            result = subprocess.run(
                [node, "--check", str(script)],
                capture_output=True,
                text=True,
            )
            assert result.returncode == 0, f"{script.name}: {result.stderr}"


class TestTheResearchFeedback:
    """A research takes seconds: the page says so and drops the old error."""

    def script(self) -> str:
        path = settings.BASE_DIR / "datadesk" / "static" / "datadesk"
        return (path / "research.js").read_text(encoding="utf-8")

    def test_the_button_says_it_is_working(self) -> None:
        script = self.script()

        assert "dataset.busy" in script

    def test_the_previous_error_is_hidden_on_submit(self) -> None:
        assert '.dd-alert' in self.script()
