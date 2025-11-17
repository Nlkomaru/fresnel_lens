// The project function defines how your document looks.
// It takes your content and some metadata and formats it.
// Go ahead and customize it to your liking!
#let project(
  title: "",
  abstract: [],
  authors: (),
  date: none,
  body,
) = {
  // Set the document's basic properties.
  set document(author: authors.map(a => a.name), title: title)
  set page(numbering: "1", number-align: center)
  set text(font: "Noto Serif CJK JP")
  // set text(font: "New Computer Modern")
  show figure.where(kind: table): set figure.caption(position: top)
  show math.equation: set text(13pt, font: "New Computer Modern Math")
  show heading.where(level: 1): it => {
    counter(math.equation).update(0)
    it
  }
  set math.equation(numbering: n => {
    numbering("(1.1)", counter(heading).get().first(), n)
  })
  show math.equation: set text(13pt, font: "New Computer Modern Math")
  // Title row.
  align(center)[
    #block(text(weight: 700, 1.75em, title))

    #date
  ]

  // Author information.
  pad(
    top: 0.5em,
    bottom: 0.5em,
    x: 2em,
    grid(
      columns: (2fr,) * calc.min(3, authors.len()),
      gutter: 2em,
      ..authors.map(author => box(width: 100%)[
        #align(center)[
          *#author.name*
        ]
        #align(center)[
          所属: #author.affiliation
        ]
        #align(center)[
          E-mail: #author.email
        ]
      ]),
    ),
  )

  // Main body.

  body
}
