# Borrow a tool

A list of tools, a first day that is not past, 1 to 14 days, a member number of six digits, a course certificate only
when the tool needs one, a note of at most 200 characters, an agreement, and a live total. "Taken" shows at the tool,
"blocked" on top, the entries stay, and a double click sends once.

## Rules

R01 • Total • borrow. A loan costs the day price times the days, and the deposit.

| Row | Operation | Kind | When | Declares | Positive | Adverse twin | Invariant twin | Witness | Unresolved | Source |
|---|---|---|---|---|---|---|---|---|---|---|
| R01.1-borrow | `total(price, days, deposit)` | Calculation | - | `result = price * days + deposit` | `total(4, 3, 20) -> 32` | `total(4, 5, 20) -> 40` | `total(3, 4, 20) -> 32` | val | - | A loan costs the day price times the days, and the deposit. |

## Epochs

| Epoch | Module | Contract |
|---|---|---|
| library | web/library/ | none |
| borrow | web/borrow/ | library ~ a form that borrows a tool |

### Shared types

| Type | Definition |
|---|---|
| Code | `enum{invalid, taken, blocked, offline}` |
| Refusal | `{code: Code; detail: string}` |
| Tool | `{id: string; name: string; dayPrice: int; deposit: int; free: bool; needsCourse: bool}` |
| Loan | `{tool: string; from: string; days: int; member: string; course: string; note: string}` |
| Receipt | `{number: string; total: int}` |
| Pane | `{dispose: Handler}` |

### Typed ports

| Port | Producer | Consumer | Operations |
|---|---|---|---|
| Library | library | borrow | `today(): string; tools(): Tool[]; borrow(loan: Loan): Receipt` |
| Desk | borrow | user | `mountForm(host: Element): Pane` |

### Interface use

| Consumer | Producer | Port | Operations used |
|---|---|---|---|
| borrow | library | Library | today, tools, borrow |

### Ownership

| Epoch | Language | Exclusive writable path |
|---|---|---|
| library | typescript | web/library/ |
| borrow | typescript | web/borrow/ |

## Screens

| Row | Kind | In | Name | Is | When | Source |
|---|---|---|---|---|---|---|
| B01-borrow | Screen | - | mountForm | - | - | A form |
| B03-borrow | Function | - | refusal | (x: unknown): Refusal \| null => typeof x === 'object' && x !== null && 'code' in x ? x as Refusal : null | - | - |
| B04-borrow | Function | - | euro | (n: number): string => '€' + n.toFixed(2) | - | - |
| B05-borrow | State | view | tools | Tool[] = [] | - | - |
| B06-borrow | State | view | tool | string = '' | - | - |
| B07-borrow | State | view | from | string = '' | - | - |
| B08-borrow | State | view | days | string = '' | - | - |
| B09-borrow | State | view | member | string = '' | - | - |
| B10-borrow | State | view | course | string = '' | - | - |
| B11-borrow | State | view | note | string = '' | - | - |
| B12-borrow | State | view | agree | boolean = false | - | - |
| B13-borrow | State | view | tried | boolean = false | - | - |
| B14-borrow | State | view | sending | boolean = false | - | - |
| B15-borrow | State | view | no | Refusal \| null = null | - | - |
| B16-borrow | State | view | receipt | Receipt \| null = null | - | - |
| B17-borrow | Function | view | chosen | () => tools.find((x) => x.id === tool) | - | - |
| B18-borrow | Function | view | span | () => /^\d+$/.test(days) && +days >= 1 && +days <= 14 ? +days : 0 | - | - |
| B19-borrow | Function | view | wrong | (): Record<string, string> => ({ tool: chosen() ? '' : 'Choose a tool.', from: from === '' ? 'Choose the first day.' : from < today() ? 'The first day is in the past.' : '', days: span() ? '' : 'Enter 1 to 14 whole days.', member: /^\d{6}$/.test(member) ? '' : 'Enter the six digits on your card.', course: chosen()?.needsCourse && course.trim() === '' ? 'This tool needs a course certificate.' : '', note: note.length > 200 ? 'Use at most 200 characters.' : '', agree: agree ? '' : 'Agree to bring the tool back.' }) | - | - |
| B20-borrow | Function | view | say | (field: string): string => field === 'tool' && no?.code === 'taken' ? no.detail : tried ? wrong()[field]! : '' | - | - |
| B21-borrow | Function | view | fine | () => Object.values(wrong()).every((x) => x === '') | - | - |
| B22-borrow | Function | view | money | (x: Tool): string => euro(x.dayPrice) + ' a day' | - | - |
| B23-borrow | Function | - | today | (): string => { const now = library.today(); return typeof now === 'string' ? now : ''; } | - | - |
| B30-borrow | On | view | open | begin | - | - |
| B31-borrow | Await | begin | got | library.tools() | - | - |
| B32-borrow | Set | begin | no | refusal(got) | - | - |
| B33-borrow | Set | begin | tools | Array.isArray(got) ? got : [] | - | - |
| B34-borrow | On | f_tool | change | tool_in | - | - |
| B35-borrow | Set | tool_in | tool | f_tool.value | - | - |
| B36-borrow | Set | tool_in | no | null | - | - |
| B37-borrow | On | f_from | input | from_in | - | - |
| B38-borrow | Set | from_in | from | f_from.value | - | - |
| B39-borrow | On | f_days | input | days_in | - | - |
| B40-borrow | Set | days_in | days | f_days.value | - | - |
| B41-borrow | On | f_member | input | member_in | - | - |
| B42-borrow | Set | member_in | member | f_member.value | - | - |
| B43-borrow | On | f_course | input | course_in | - | - |
| B44-borrow | Set | course_in | course | f_course.value | - | - |
| B45-borrow | On | f_note | input | note_in | - | - |
| B46-borrow | Set | note_in | note | f_note.value | - | - |
| B47-borrow | On | f_agree | change | agree_in | - | - |
| B48-borrow | Set | agree_in | agree | f_agree.checked | - | - |
| B50-borrow | On | form | submit | send | once | - |
| B51-borrow | Set | send | tried | true | - | - |
| B52-borrow | Set | send | no | null | - | - |
| B53-borrow | Set | send | sending | fine() | - | - |
| B54-borrow | Call | send | - | queueMicrotask(() => form.querySelector<HTMLElement>('[aria-invalid=true]')?.focus()) | !fine() | - |
| B55-borrow | Await | send | answer | library.borrow({ tool, from, days: +days, member, course: chosen()?.needsCourse ? course : '', note }) | fine() | - |
| B56-borrow | Set | send | sending | false | - | - |
| B57-borrow | Set | send | no | refusal(answer) | - | - |
| B58-borrow | Set | send | receipt | 'number' in answer ? answer : null | - | - |
| B60-borrow | On | again | click | reset | - | - |
| B61-borrow | Set | reset | tool | '' | - | - |
| B62-borrow | Set | reset | from | '' | - | - |
| B63-borrow | Set | reset | days | '' | - | - |
| B64-borrow | Set | reset | member | '' | - | - |
| B65-borrow | Set | reset | course | '' | - | - |
| B66-borrow | Set | reset | note | '' | - | - |
| B67-borrow | Set | reset | agree | false | - | - |
| B68-borrow | Set | reset | tried | false | - | - |
| B69-borrow | Set | reset | receipt | null | - | - |
| E01-borrow | Element | host | pane | section aria-label="Borrow a tool" | - | - |
| E02-borrow | Element | pane | title | h2 | - | - |
| E03-borrow | Text | title | - | "Borrow a tool" | - | - |
| E04-borrow | Element | pane | top | p role="alert" data-testid="refusal" | if no !== null && no.code !== 'taken' | - |
| E05-borrow | Text | top | - | no?.detail | - | - |
| E06-borrow | Element | pane | done | div role="status" data-testid="done" | if receipt !== null | - |
| E07-borrow | Element | done | thanks | p | - | - |
| E08-borrow | Text | thanks | - | 'Loan ' + receipt?.number + ' is booked. You pay ' + euro(receipt?.total ?? 0) + ' at the desk.' | - | - |
| E09-borrow | Element | done | again | button type="button" data-testid="again" | - | - |
| E10-borrow | Text | again | - | "Borrow another" | - | - |
| E11-borrow | Element | pane | form | form novalidate="" | if receipt === null | - |
| E12-borrow | Element | form | r_tool | div | - | - |
| E13-borrow | Element | r_tool | l_tool | label for="tool" | - | - |
| E14-borrow | Text | l_tool | - | "Tool" | - | - |
| E15-borrow | Element | r_tool | f_tool | select id="tool" data-testid="tool" aria-invalid={String(say('tool') !== '')} aria-describedby="tool-p" .value={tool} | - | - |
| E16-borrow | Element | f_tool | o_none | option value="" | - | - |
| E17-borrow | Text | o_none | - | "Choose a tool" | - | - |
| E18-borrow | Element | f_tool | o_tool | option value={x.id} disabled={!x.free} | for x of tools by x.id | - |
| E19-borrow | Text | o_tool | - | x.name + (x.free ? ', ' + money(x) : ', out on loan') | - | - |
| E20-borrow | Element | r_tool | p_tool | p id="tool-p" data-testid="tool-problem" | if say('tool') !== '' | - |
| E21-borrow | Text | p_tool | - | say('tool') | - | - |
| E22-borrow | Element | form | r_from | div | - | - |
| E23-borrow | Element | r_from | l_from | label for="from" | - | - |
| E24-borrow | Text | l_from | - | "First day" | - | - |
| E25-borrow | Element | r_from | f_from | input type="date" id="from" data-testid="from" min={today()} aria-invalid={String(say('from') !== '')} aria-describedby="from-p" .value={from} | - | - |
| E26-borrow | Element | r_from | p_from | p id="from-p" data-testid="from-problem" | if say('from') !== '' | - |
| E27-borrow | Text | p_from | - | say('from') | - | - |
| E28-borrow | Element | form | r_days | div | - | - |
| E29-borrow | Element | r_days | l_days | label for="days" | - | - |
| E30-borrow | Text | l_days | - | "Days (1 to 14)" | - | - |
| E31-borrow | Element | r_days | f_days | input inputmode="numeric" id="days" data-testid="days" aria-invalid={String(say('days') !== '')} aria-describedby="days-p" .value={days} | - | - |
| E32-borrow | Element | r_days | p_days | p id="days-p" data-testid="days-problem" | if say('days') !== '' | - |
| E33-borrow | Text | p_days | - | say('days') | - | - |
| E34-borrow | Element | form | r_member | div | - | - |
| E35-borrow | Element | r_member | l_member | label for="member" | - | - |
| E36-borrow | Text | l_member | - | "Member number" | - | - |
| E37-borrow | Element | r_member | f_member | input inputmode="numeric" id="member" data-testid="member" aria-invalid={String(say('member') !== '')} aria-describedby="member-p" .value={member} | - | - |
| E38-borrow | Element | r_member | p_member | p id="member-p" data-testid="member-problem" | if say('member') !== '' | - |
| E39-borrow | Text | p_member | - | say('member') | - | - |
| E40-borrow | Element | form | r_course | div | if chosen()?.needsCourse | - |
| E41-borrow | Element | r_course | l_course | label for="course" | - | - |
| E42-borrow | Text | l_course | - | "Course certificate" | - | - |
| E43-borrow | Element | r_course | f_course | input id="course" data-testid="course" aria-invalid={String(say('course') !== '')} aria-describedby="course-p" .value={course} | - | - |
| E44-borrow | Element | r_course | p_course | p id="course-p" data-testid="course-problem" | if say('course') !== '' | - |
| E45-borrow | Text | p_course | - | say('course') | - | - |
| E46-borrow | Element | form | r_note | div | - | - |
| E47-borrow | Element | r_note | l_note | label for="note" | - | - |
| E48-borrow | Text | l_note | - | "Note (optional)" | - | - |
| E49-borrow | Element | r_note | f_note | textarea rows="3" id="note" data-testid="note" aria-invalid={String(say('note') !== '')} aria-describedby="note-p" .value={note} | - | - |
| E50-borrow | Element | r_note | p_note | p id="note-p" data-testid="note-problem" | if say('note') !== '' | - |
| E51-borrow | Text | p_note | - | say('note') | - | - |
| E52-borrow | Element | form | r_agree | div | - | - |
| E53-borrow | Element | r_agree | l_agree | label | - | - |
| E54-borrow | Element | l_agree | f_agree | input type="checkbox" data-testid="agree" aria-invalid={String(say('agree') !== '')} aria-describedby="agree-p" .checked={agree} | - | - |
| E55-borrow | Text | l_agree | - | "I will bring the tool back clean and on time" | - | - |
| E56-borrow | Element | r_agree | p_agree | p id="agree-p" data-testid="agree-problem" | if say('agree') !== '' | - |
| E57-borrow | Text | p_agree | - | say('agree') | - | - |
| E58-borrow | Element | form | sum | p data-testid="total" role="status" | - | - |
| E59-borrow | Text | sum | - | chosen() && span() ? 'Total ' + euro(Number(rules.total(chosen()!.dayPrice, span(), chosen()!.deposit))) + ', of which ' + euro(chosen()!.deposit) + ' comes back' : 'Choose a tool and the days to see the total.' | - | - |
| E60-borrow | Element | form | go | button type="submit" data-testid="send" disabled={sending} | - | - |
| E61-borrow | Text | go | - | sending ? 'Sending…' : 'Borrow' | - | - |
| A01-borrow | Answer | - | dispose | end | - | - |
| S01-borrow | Style | pane | pane | color-scheme: light dark; --ink: #1c2430; --paper: #ffffff; --ground: #f3f5f8; --line: #7b8796; --main: #1f5fbf; --on: #ffffff; --bad: #a3261b; box-sizing: border-box; min-height: 100%; padding: 24px; background-color: var(--ground); color: var(--ink); font: 16px/1.45 system-ui, sans-serif | - | - |
| S02-borrow | Style | pane | pane | --ink: #e8ecf2; --paper: #1d232c; --ground: #14181e; --line: #8391a3; --main: #8db8ff; --on: #10151c; --bad: #ff9d92 | (prefers-color-scheme: dark) | - |
| S03-borrow | Style | title | title | margin: 0 auto 16px; max-width: 560px; font-size: 24px | - | - |
| S04-borrow | Style | form | form | display: grid; grid-template-columns: 1fr 1fr; gap: 16px; max-width: 560px; margin: 0 auto | - | - |
| S05-borrow | Style | r_tool | r_tool, r_member, r_course, r_note, r_agree, sum | grid-column: 1 / -1 | - | - |
| S06-borrow | Style | l_tool | l_tool, l_from, l_days, l_member, l_course, l_note | display: block; margin-bottom: 4px; font-weight: 600 | - | - |
| S07-borrow | Style | f_tool | f_tool, f_from, f_days, f_member, f_course, f_note | box-sizing: border-box; width: 100%; min-height: 42px; padding: 8px 10px; border: 1px solid var(--line); border-radius: 6px; background-color: var(--paper); color: var(--ink); font: inherit | - | - |
| S08-borrow | Style | f_tool | f_tool[aria-invalid=true], f_from[aria-invalid=true], f_days[aria-invalid=true], f_member[aria-invalid=true], f_course[aria-invalid=true], f_note[aria-invalid=true] | border: 2px solid var(--bad) | - | - |
| S09-borrow | Style | p_tool | p_tool, p_from, p_days, p_member, p_course, p_note, p_agree, top | margin: 4px 0 0; color: var(--bad); font-size: 15px | - | - |
| S10-borrow | Style | top | top, done | max-width: 560px; box-sizing: border-box; margin: 0 auto 16px; padding: 12px 14px; border: 1px solid currentcolor; border-radius: 8px; background-color: var(--paper) | - | - |
| S11-borrow | Style | l_agree | l_agree | display: flex; gap: 10px; align-items: center | - | - |
| S12-borrow | Style | f_agree | f_agree | width: 20px; height: 20px; margin: 0; accent-color: var(--main) | - | - |
| S13-borrow | Style | sum | sum | margin: 0; font-weight: 600 | - | - |
| S14-borrow | Style | go | go, again | grid-column: 1 / -1; justify-self: start; min-height: 44px; padding: 8px 24px; border: 0; border-radius: 6px; background-color: var(--main); color: var(--on); font: inherit; font-weight: 600 | - | - |
| S15-borrow | Style | go | go:focus-visible, again:focus-visible, f_tool:focus-visible, f_from:focus-visible, f_days:focus-visible, f_member:focus-visible, f_course:focus-visible, f_note:focus-visible, f_agree:focus-visible | outline: 3px solid var(--main); outline-offset: 2px | - | - |
