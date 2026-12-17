;;; maru v0.0002: balanced decision-tree dispatch (match-dt)
(define-function dt-class (x)
  (match-dt x
    (red 1) (green 2) (blue 3) (cyan 4) (magenta 5)
    (yellow 6) (black 7) (white 8) (orange 9) (purple 10)
    (pink 11) (brown 12) (gray 13) (lime 14) (navy 15)
    (_ 0)))
(emit "DT"
      (list (dt-class 'red) (dt-class 'white) (dt-class 'navy)
            (dt-class 'yellow) (dt-class 'nope)))
(emit "DT-EXP"
      (expand '(match-dt x (red 1) (green 2) (blue 3) (cyan 4)
                        (magenta 5) (yellow 6) (black 7) (white 8)
                        (orange 9) (purple 10) (pink 11) (brown 12)
                        (gray 13) (lime 14) (navy 15) (_ 0))))
