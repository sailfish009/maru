;;; arc-base.l — 0531: 부트스트랩용 arc 결합자 함수부만 (define-form 확장 폼 제외).
;;; 이유: arc.l 의 (define-form fn ...) 이 define-vm-function 인자 목록 (fn) 을 확장해 충돌(D1).
;;; reader 설탕 [...] 는 evaluator/reader.l 이 담당하고, 이 파일은 함수 라이브러리다.
(define-function arc-keep (f xs)
  (if (not (pair? xs)) ()
      (if (f (car xs)) (cons (car xs) (arc-keep f (cdr xs))) (arc-keep f (cdr xs)))))
(define-function arc-rem (f xs)
  (if (not (pair? xs)) ()
      (if (f (car xs)) (arc-rem f (cdr xs)) (cons (car xs) (arc-rem f (cdr xs))))))
(define-function arc-some (f xs)
  (if (not (pair? xs)) false
      (if (f (car xs)) (car xs) (arc-some f (cdr xs)))))
(define-function arc-all (f xs)
  (if (not (pair? xs)) true
      (if (f (car xs)) (arc-all f (cdr xs)) false)))
(define-function arc-accum (f xs)
  (if (not (pair? xs)) ()
      (if (f (car xs)) (cons (car xs) (arc-accum f (cdr xs))) (arc-accum f (cdr xs)))))
(define-function arc-compose (f g) (lambda (x) (f (g x))))
(define-function arc-complement (f) (lambda (x) (not (f x))))
(define-function arc-dedup (xs)
  (if (not (pair? xs)) ()
      (cons (car xs) (arc-dedup (arc-rem (lambda (y) (equal y (car xs))) (cdr xs))))))

(define-function arc-append (xs ys)
  (if (not (pair? xs)) ys (cons (car xs) (arc-append (cdr xs) ys))))
(define-function arcm (f xs)
  (if (not (pair? xs)) () (arc-append (f (car xs)) (arcm f (cdr xs)))))
(define-function arc-mappend (f xs) (arcm f xs))
(define-function arc-begin (body)
  (if (not (pair? (cdr body))) (car body) (cons (string->symbol "begin") body)))


;;; --- 0488: Arc 이름 그대로(무접두) 별칭 ---
;;; 0486 실측: Maru 코어 예약어 평균 7.9자 vs Arc 3.8자. 결합자만 `arc-` 접두어 때문에 Arc보다 길었다.
;;; 코어·DLM 전체에서 keep/rem/some/all/dedup/mappend 는 미정의(충돌 없음)임을 확인하고 별칭을 둔다.
(define-function keep (f xs) (arc-keep f xs))
(define-function rem (f xs) (arc-rem f xs))
(define-function some (f xs) (arc-some f xs))
(define-function all (f xs) (arc-all f xs))
(define-function dedup (xs) (arc-dedup xs))
(define-function mappend (f xs) (arc-mappend f xs))
