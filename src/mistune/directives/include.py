import os
from typing import TYPE_CHECKING, Any, Dict, List, Match, Union

from ._base import BaseDirective, DirectivePlugin

if TYPE_CHECKING:
    from ..block_parser import BlockParser
    from ..core import BaseRenderer, BlockState
    from ..markdown import Markdown

class Include(DirectivePlugin):
    def parse(
        self, block: "BlockParser", m: Match[str], state: "BlockState"
    ) -> Union[Dict[str, Any], List[Dict[str, Any]]]:
        source_file = state.env.get("__file__")
        if not source_file:
            return {'type': 'block_error', 'raw': 'Missing source file'}

        encoding = 'utf-8'
        options = self.parse_options(m)
        if options:
            attrs = dict(options)
            if 'encoding' in attrs:
                encoding = attrs['encoding']
        else:
            attrs = {}

        relpath = self.parse_title(m)
        dest = os.path.join(os.path.dirname(source_file), relpath)
        dest = os.path.normpath(dest)

        if dest == source_file:
            return {
                'type': 'block_error',
                'raw': 'Could not include self: ' + relpath,
            }

        if not os.path.isfile(dest):
            return {
                'type': 'block_error',
                'raw': 'Could not find file: ' + relpath,
            }

        with open(dest, 'rb') as f:
            content = f.read().decode(encoding)

        ext = os.path.splitext(relpath)[1]
        if ext in {'.md', '.markdown', '.mkd'}:
            new_state = block.state_cls()
            new_state.env['__file__'] = dest
            new_state.process(content)
            block.parse(new_state)
            return new_state.tokens

        elif ext in {'.html', '.xhtml', '.htm'}:
            return {'type': 'block_html', 'raw': content}

        attrs['filepath'] = dest
        return {
            'type': 'include',
            'raw': content,
            'attrs': attrs,
        }

    def __call__(self, directive: BaseDirective, md: 'Markdown') ->None:
        """Register the include directive renderer with the Markdown engine.
        This method attempts multiple integration points to accommodate
        different markdown extension APIs. It wires the 'include' token type
        to render_html_include, passing along any 'raw' content and 'attrs'
        collected during parsing.
        """
        def _render(renderer=None, token=None, **kwargs):
            # token-based API: token is a dict with 'raw' and 'attrs'
            if isinstance(token, dict):
                text = token.get('raw', '')
                attrs = token.get('attrs', {}) or {}
            elif isinstance(token, str):
                text = token
                attrs = kwargs or {}
            else:
                text = ''
                attrs = kwargs or {}
            return render_html_include(renderer, text, **attrs)

        # Try various extension points
        if hasattr(directive, 'register'):
            try:
                directive.register('include', _render)
                return
            except Exception:
                pass

        renderer = getattr(md, 'renderer', None)
        if renderer and hasattr(renderer, 'register'):
            try:
                renderer.register('include', _render)
                return
            except Exception:
                pass

        # Fallback: store in a generic mapping for manual lookup by the engine
        if not hasattr(md, '_directive_includes'):
            try:
                setattr(md, '_directive_includes', {})
            except Exception:
                pass
        if hasattr(md, '_directive_includes'):
            md._directive_includes['include'] = _render


def render_html_include(renderer: "BaseRenderer", text: str, **attrs: Any) -> str:
    return '<pre class="directive-include">\n' + text + "</pre>\n"
