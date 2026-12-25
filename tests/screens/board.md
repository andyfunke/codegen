# A list of notes that can be moved by key, opened, filtered and closed

## Epochs

| Epoch | Module | Contract |
|---|---|---|
| notes | web/notes/ | none |
| board | web/board/ | notes ~ shows the notes |

### Shared types

| Type | Definition |
|---|---|
| Refusal | `{code: string; detail: string}` |
| Note | `{id: string; text: string; mine: bool}` |
| Shown | `{close: Handler; count: int}` |

### Typed ports

| Port | Producer | Consumer | Operations |
|---|---|---|---|
| Notes | notes | board | `list(filter: string): Note[]; detail(id: string): string; move(id: string, by: int): void; watch(listener: Handler): Handler` |
| Board | board | user | `show(host: Element, heading: string): Shown; flash(host: Element): void; title(name: string): string` |

### Interface use

| Consumer | Producer | Port | Operations used |
|---|---|---|---|
| board | notes | Notes | list, detail, move, watch |

### Ownership

| Epoch | Language | Exclusive writable path |
|---|---|---|
| notes | typescript | web/notes/ |
| board | typescript | web/board/ |

## Screens

| Row | Kind | In | Name | Is | When | Source |
|---|---|---|---|---|---|---|
| B01-board | Screen | - | show | - | - | - |
| B02-board | State | - | shown | number = 0 | - | - |
| B03-board | State | view | rows | Note[] = [] | - | - |
| B04-board | State | view | filter | string = '' | - | - |
| B05-board | State | view | keys | string = '' | - | - |
| B06-board | On | view | open | begin | - | - |
| B07-board | Set | begin | shown | shown + 1 | - | - |
| B08-board | Hold | begin | - | hush(notes.watch(() => void load())) | - | - |
| B10-board | Function | - | hush | (stop: unknown): (() => void) => () => { if (typeof stop === 'function') stop(); } | - | - |
| B11-board | Call | begin | - | void load() | - | - |
| B12-board | On | view | - | load | latest | - |
| B13-board | Await | load | got | notes.list(filter) | - | - |
| B14-board | Set | load | rows | Array.isArray(got) ? got : [] | - | - |
| B15-board | On | document | keydown | keys = keys + event.key | if event.key.length === 1 | - |
| B16-board | On | window | keydown | void notes.detail('key ' + event.key) | if event.key === 'y' | - |
| B20-board | Element | host | pane | section aria-label={heading} | - | - |
| B21-board | Element | host | badge | p data-testid="badge" hidden={keys === ''} | - | - |
| B22-board | Text | badge | - | keys | - | - |
| B23-board | Element | pane | find | input data-testid="find" aria-label="Filter" .value={filter} | - | - |
| B24-board | On | find | input | seek | - | - |
| B25-board | Set | seek | filter | find.value | - | - |
| B26-board | Call | seek | - | void load() | - | - |
| B27-board | Element | pane | items | ul | - | - |
| B28-board | Element | items | item | li data-testid="item" data-id={x.id} tabindex="0" | for x of rows by x.id | - |
| B29-board | Text | item | - | x.text | - | - |
| B30-board | State | item | detail | string = '' | - | - |
| B31-board | On | item | open | peek | - | - |
| B32-board | Await | peek | said | notes.detail(x.id) | x.mine | - |
| B33-board | Set | peek | detail | typeof said === 'string' ? said : '' | - | - |
| B34-board | Element | item | more | em data-of={x.id} title={detail === '' ? undefined : detail} | if x.mine | - |
| B35-board | Text | more | - | " — <b>" | - | - |
| B36-board | Text | more | - | detail | - | - |
| B37-board | On | item | keydown | notes.move(x.id, event.key === 'ArrowUp' ? -1 : 1) | if event.key.startsWith('Arrow') | - |
| B38-board | On | item | click | save | once | - |
| B39-board | Await | save | - | notes.move(x.id, 1) | - | - |
| B40-board | Style | - | item, item:hover | margin: 0; color: rgb(1, 2, 3) | - | - |
| B41-board | Style | - | item | color: rgb(4, 5, 6) | (min-width: 5000px) | - |
| B42-board | Style | - | items > item:not(find, badge) | padding: 7px | - | - |
| B43-board | Style | - | @keyframes glow | from { opacity: 0 } to { opacity: 1 } | - | - |
| B44-board | Style | - | item::after | content: '\201C`${1}' | - | - |
| B45-board | Answer | - | close | end | - | - |
| B46-board | Answer | - | count | shown | - | - |
| B50-board | Screen | - | flash | - | - | - |
| B51-board | Element | host | spark | strong data-testid="spark" | - | - |
| B52-board | Text | spark | - | node document.createElement('hr') | - | - |
| B53-board | Text | spark | - | a \|\| 'none' | - | - |
| B54-board | State | view | a | string = '' | - | - |
