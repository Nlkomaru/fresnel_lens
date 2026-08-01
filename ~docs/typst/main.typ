#import "@preview/charged-ieee:0.1.4": *
#import "@preview/colorful-boxes:1.2.0": *
#import "@preview/codelst:2.0.2": sourcecode

#show: ieee.with(
   title: [Optical Features of Fresnel Lenses and Simulation on Unity ShaderLab/GLSL],
  abstract: [
    We investigate the optical features of Fresnel lenses 
    and simulate the behavior of Fresnel lens shaders on Unity ShaderLab/GLSL.
    We find that the Fresnel lens shader can be used to create a beautiful object.
  ],
  authors: (
    (
      name: "Nikomaru",
      location: [Nagano, Japan],
      email: "nikomaru@nikomaru.dev"
    ),
   
  ),
  
  index-terms: ("ShaderLab", "GLSL", "Fresnel lens", "Optical feature"),
  bibliography: bibliography("works.bib"),
)

#figure(
  image("./images/036A6497-scaled.webp"),
  caption: [A small lamp with a Fresnel lens @fresnel_lens_meiji],
)

#set text(size: 10.5pt)

= Introduction

The Fresnel lens is a type of optical lens invented by Augustin-Jean Fresnel in the 19th century for use in lighthouses. Its design allows for a large aperture and short focal length without the weight and bulk of a conventional lens by dividing the lens into a set of concentric annular sections. This makes it both lightweight and highly efficient at focusing light. In this project, I investigate the optical properties of Fresnel lenses and present a shader implementation that visually replicates their characteristic appearance.

= Implementation

== Parapater

#lorem(100)

- 
