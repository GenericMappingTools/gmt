Using Typst Expressions in GMT
==============================

`Typst <https://typst.app>`_ is a modern typesetting system with excellent support for mathematics.  GMT can use it
to place equations in titles, subtitles and axis labels (via **-B**), in single lines of text placed via :doc:`/text`,
and in panel tags set via :doc:`/subplot` **set -A**, i.e., in the same places as
:doc:`LaTeX expressions </reference/gmt-latex>`.  The difference is that Typst is a single executable of about 50 MB
that needs no other packages or fonts, and that it is much faster.

.. figure:: /_images/GMT_typst.*
   :width: 500 px
   :align: center

   Example of using a Typst equation in the x-axis label via
   -Bxaf+l"<typst>nabla^4 psi - Delta sigma_(x x)^2 quad ("MPa")</typst>".

.. toggle::

   Here is the source script for the figure above:

   .. literalinclude:: /_verbatim/GMT_typst.txt

Installing Typst
----------------

GMT does not include Typst.  The simplest way to get it is to let GMT download it::

    gmt --install-typst

GMT shows what it will download and where it will place it, and does nothing unless you answer *y*.  In scripts, use
``gmt --install-typst=yes`` (or ``=y``) to skip the question.  GMT never downloads Typst by itself.  The executable comes from the
latest `Typst release <https://github.com/typst/typst/releases>`_ and is only used if its checksum matches the one
published there.  It is placed in the GMT bin directory or, if you cannot write there, in ~/.gmt/bin, where GMT finds it even if
that directory is not in your search path.  To uninstall, just delete that file.

You may also install Typst yourself, version 0.12 or later.  GMT always prefers a typst in your search path.

- **Windows**: ``winget install --id Typst.Typst``
- **macOS**: ``brew install typst``
- **Any system with conda**: ``conda install -c conda-forge typst``
- **Any system, including Linux**: Download the executable from the
  `Typst releases <https://github.com/typst/typst/releases>`_ and place it in a directory in your search path.

If you installed it yourself, open a new terminal and check that it is ready with::

    typst --version

Syntax
------

Enclose the expression with the markers <typst> and </typst>::

    gmt basemap -R0/10/0/10 -JX10c -Byaf -Bxaf+l"Stress <typst>sigma_(x x)^2</typst> (MPa)" -png map

What goes between the markers is `Typst math <https://typst.app/docs/reference/math/>`_, without the enclosing $
signs that Typst itself uses.  A string may have several expressions.  Everything outside the markers is plain text.
Always place the string in quotes, since < and > have a special meaning in the shells.

Typst math is similar to LaTeX but without the backslashes.  Here are some examples:

=================================  =================================  ==========================
LaTeX                              Typst                              Comment
=================================  =================================  ==========================
``\Delta g = 2\pi\rho Gh``         ``Delta g = 2 pi rho G h``         Separate symbols by spaces
``\sigma_{xx}^2``                  ``sigma_(x x)^2``                  Group with parentheses
``\frac{\partial u}{\partial t}``  ``(partial u)/(partial t)``        Fraction
``\sqrt{\frac{a}{b}}``             ``sqrt(a/b)``                      Square root
``\int_0^\infty f(x)\,dx``         ``integral_0^oo f(x) dif x``       Integral
``\mathbf{k}``                     ``bold(k)``                        Bold (still slanted)
``10\,\mathrm{km}``                ``10 "km"``                        Text inside math
``\color{red}{x}``                 ``#text(red)[$x$]``                Color
=================================  =================================  ==========================

Note that consecutive letters are taken as the name of a symbol or function, hence ``x x`` and not ``xx``.
All `symbols <https://typst.app/docs/reference/symbols/sym/>`_ are listed in the Typst documentation.

Things to know
--------------

- Expressions are set in the compact style used for equations inside a line of text.  For full-size fractions, sums
  and integrals, use the Typst function *display*, e.g., <typst>display(sum_(n=1)^oo 1/n^2)</typst>.
- In options such as **-B**, a plus sign followed by a letter may be mistaken for a GMT modifier, so place
  spaces around plus signs, i.e., use <typst>a + s</typst> and not <typst>a+s</typst>.
- The size and color of the current GMT font (e.g., :term:`FONT_LABEL`) are used for the entire string.
- Typst cannot use the PostScript fonts, so the plain text is set with a similar font from your system, if
  there is one (e.g., Arial for Helvetica), otherwise with the Typst default font.  Hence, it may look slightly
  different on another computer.  Equations, including any "text" inside them, always use the math font that comes
  with Typst and look the same everywhere.
- GMT text escape sequences, such as @~ or @-, are not interpreted in a string with Typst expressions.
- You cannot mix LaTeX and Typst expressions in the same string, but you can use them in the same plot.
- In :doc:`/text`, these expressions cannot be used with **-G** or with filled or outlined text boxes.
- All text is converted to outlines, hence it cannot be searched or selected in a PDF file.
- Images, colored glyphs (e.g., emojis) and clipping are not supported.

Technical Details
-----------------

GMT writes the string to a small file in a temporary directory, runs ``typst compile`` to convert it to an SVG file,
translates that to an Encapsulated PostScript file (EPS), and places it in the location instead of the regular text.
If Typst finds an error in your expression, then GMT shows the message from Typst and leaves out the string.  For
instance, the unfinished expression <typst>frac(a</typst> gives::

    basemap [ERROR]: Typst was unable to process "<typst>frac(a</typst>" (error 1):
    error: unclosed delimiter

If GMT instead reports that typst was not found, then see `Installing Typst`_ above.
