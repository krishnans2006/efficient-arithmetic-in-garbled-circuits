#let template(
  title: str,
  author: str,
  date: datetime,
  abstract: str,
  doc,
) = {
  set page(
    paper: "us-letter",
    numbering: "1",
    margin: 1.65in,
  )

  set text(
    font: "New Computer Modern",
    size: 11pt,
  )

  set document(
    author: author,
    date: date,
    title: title,
  )

  set heading(
    numbering: "1.1.1 ",
  )

  set cite(style: "alphanumeric")

  show heading: set block(
    above: 1.8em,
    below: 1.2em,
  )

  set par(
    first-line-indent: 0.25in,
    leading: 0.65em,
    spacing: 0.65em,
    justify: true,
  )

  show outline.entry.where(level: 1): set outline.entry(fill: none)
  show outline.entry.where(level: 1): set block(above: 1.6em)
  show outline.entry.where(level: 1): set text(weight: "bold")

  show enum.where(tight: false): set enum(
    spacing: 1.4em,
    indent: 1.25em,
    numbering: (..n) => {
      let level = n.pos().len() - 1
      let pattern = ("1", "(a").at(level, default: "a")
      let suffix = ".)".at(level, default: ")")
      numbering(pattern, n.pos().last()) + suffix
    },
    full: true,
  )

  show enum.where(tight: true): set enum(
    spacing: 0.6em,
    indent: 0.5em,
    numbering: (..n) => {
      let level = n.pos().len() - 1
      let pattern = ("1", "(a").at(level, default: "a")
      let suffix = ".)".at(level, default: ")")
      numbering(pattern, n.pos().last()) + suffix
    },
    full: true,
  )

  show list.where(tight: false): set list(
    spacing: 1.25em,
    indent: 1.25em,
    body-indent: 0.35em,
    marker: (
      text(16pt, [•], baseline: -2.5pt),
      text(16pt, [--], baseline: -2.5pt),
    ),
  )

  show list.where(tight: true): set list(
    spacing: 0.6em,
    indent: 0.5em,
    body-indent: 0.5em,
    marker: (
      text(16pt, [•], baseline: -2.5pt),
      text(14pt, [--], baseline: -1.5pt),
    ),
  )

  // Top margin for enums/lists
  show enum: it => block(spacing: enum.spacing, breakable: true, it)
  show list: it => block(spacing: list.spacing, breakable: true, it)
  show list.where(tight: true): it => block(spacing: list.spacing * 1.5, breakable: true, it)
  show enum.where(tight: true): it => block(spacing: enum.spacing * 1.5, breakable: true, it)

  set math.equation(numbering: "(1)")
  show math.equation: set block(spacing: 1.25em, breakable: false)

  show math.equation: set stack(
    spacing: 0.65em,
  )

  show stack: st => {
    align(left)[
      #set math.lr(size: 100%)
      #st
    ]
  }

  show figure: set block(spacing: 2em, breakable: false)
  show figure: set math.equation(numbering: none)

  let cover_page = align(center)[
    #v(3.9em)

    #text(size: 18pt)[
      #title
    ]

    #v(0.4em)

    #author

    #v(0.8em)

    #text(size: 1.1em)[
      #date.display("[month repr:long] [day padding:none], [year padding:none]")
    ]

    #v(4em)

    *Abstract*
    #v(0.5em)
    #abstract
  ]

  cover_page
  pagebreak()

  outline(depth: 3)
  pagebreak()

  doc

  pagebreak()

  // Typst supports multiple bib files, but not cross-references
  // So, we use this hack to merge the files as bytes
  // Note that even crypto.bib uses cross-references into abbrev0.bib, so this is not specific to crypto_crossref.bib
  bibliography(
    bytes(("abbrev0.bib", "crypto_crossref.bib", "custom.bib").map(read).join("\n")),
    title: "References",
    style: "association-for-computing-machinery",
  )
}

#let bigeq(content) = {
  set math.lr(size: 125%)
  content
}
