#import "template.typ": *
#import "@preview/colorful-boxes:1.2.0": *
#import "@preview/codelst:2.0.2": sourcecode


// Take a look at the file `template.typ` in the file panel
// to customize this template and discover how it works.
#show: project.with(
  title: "Fresnel Lens Shader",
  authors: (
    (
      name: "Nikomaru",
      email: "nikomaru@nikomaru.dev",
      affiliation: "Nikomaru",
    ),
  ),
  date: datetime.today().display("[month repr:short] [day], [year]"),
)

#set text(size: 10.5pt)

#set heading(numbering: "1.")
#set enum(numbering: "1.a.i)")
#show heading: set block(below: 1em, above: 1.5em)

#show figure: set block(below: 2em, above: 4em)

= Fresnel Lens Shader