# 요약 포함량 측정 방법 비교 (보고서 135건, 문장 7544개)

트리플: 문장당 평균 3.77개, 트리플 없는 문장 0개

## 주제 클러스터 품질 (유형 | 인코더)

| 그룹 | 방법 | 주제 수 | kNN 이웃 유지 | 판정 짝 같은 주제 | 우연 | lift |
|---|---|---|---|---|---|---|
| 정기 시황|ko-sroberta-multitask | kgn_overlap_a0.7 | 22 | 0.586 | 0.6758 | 0.058 | 11.66 |
| 정기 시황|ko-sroberta-multitask | kgn_overlap_a1.0 | 21 | 0.4356 | 0.701 | 0.0619 | 11.33 |
| 정기 시황|ko-sroberta-multitask | kgn_idf_cosine_a1.0 | 23 | 0.6035 | 0.618 | 0.0553 | 11.17 |
| 정기 시황|ko-sroberta-multitask | kgn_jaccard_a1.0 | 21 | 0.6273 | 0.6283 | 0.0587 | 10.7 |
| 정기 시황|ko-sroberta-multitask | kgn_jaccard_a0.7 | 19 | 0.7265 | 0.5849 | 0.0625 | 9.36 |
| 정기 시황|ko-sroberta-multitask | kgn_overlap_a0.5 | 19 | 0.6952 | 0.6101 | 0.0654 | 9.33 |
| 정기 시황|ko-sroberta-multitask | kgn_idf_cosine_a0.7 | 18 | 0.708 | 0.5905 | 0.0651 | 9.07 |
| 정기 시황|ko-sroberta-multitask | snn | 31 | 0.6315 | 0.3666 | 0.0428 | 8.56 |
| 정기 시황|ko-sroberta-multitask | kgn_jaccard_a0.5 | 19 | 0.8053 | 0.5289 | 0.0706 | 7.49 |
| 정기 시황|ko-sroberta-multitask | kgn_idf_cosine_a0.5 | 16 | 0.7916 | 0.5611 | 0.0772 | 7.26 |
| 정기 시황|ko-sroberta-multitask | kgn_adamic_adar_a0.5 | 23 | 0.9708 | 0.3895 | 0.0552 | 7.06 |
| 정기 시황|ko-sroberta-multitask | kgn_overlap_a0.3 | 18 | 0.8238 | 0.5149 | 0.0751 | 6.85 |
| 정기 시황|ko-sroberta-multitask | kgn_adamic_adar_a0.7 | 22 | 0.9589 | 0.396 | 0.0589 | 6.72 |
| 정기 시황|ko-sroberta-multitask | kgn_adamic_adar_a1.0 | 20 | 0.9407 | 0.4286 | 0.0698 | 6.14 |
| 정기 시황|ko-sroberta-multitask | kgn_jaccard_a0.1 | 19 | 0.9659 | 0.41 | 0.0674 | 6.08 |
| 정기 시황|ko-sroberta-multitask | kgn_adamic_adar_a0.3 | 18 | 0.9821 | 0.4221 | 0.0699 | 6.04 |
| 정기 시황|ko-sroberta-multitask | kgn_jaccard_a0.3 | 18 | 0.8903 | 0.4669 | 0.0776 | 6.02 |
| 정기 시황|ko-sroberta-multitask | kgn_idf_cosine_a0.1 | 20 | 0.9638 | 0.4128 | 0.0698 | 5.91 |
| 정기 시황|ko-sroberta-multitask | kgn_overlap_a0.1 | 19 | 0.9468 | 0.4109 | 0.0698 | 5.88 |
| 정기 시황|ko-sroberta-multitask | kgn_idf_cosine_a0.3 | 16 | 0.8817 | 0.4888 | 0.0832 | 5.88 |
| 정기 시황|ko-sroberta-multitask | kgn_adamic_adar_a0.1 | 20 | 0.9938 | 0.4268 | 0.0726 | 5.88 |
| 정기 시황|ko-sroberta-multitask | knn | 18 | 1.0 | 0.4268 | 0.0808 | 5.28 |
| 이슈|ko-sroberta-multitask | kgn_overlap_a1.0 | 20 | 0.8513 | 0.853 | 0.0683 | 12.5 |
| 이슈|ko-sroberta-multitask | snn | 24 | 0.6357 | 0.7509 | 0.0617 | 12.18 |
| 이슈|ko-sroberta-multitask | kgn_jaccard_a0.5 | 18 | 0.9589 | 0.8233 | 0.0722 | 11.41 |
| 이슈|ko-sroberta-multitask | kgn_idf_cosine_a0.5 | 18 | 0.9542 | 0.826 | 0.0732 | 11.28 |
| 이슈|ko-sroberta-multitask | kgn_idf_cosine_a0.3 | 18 | 0.9713 | 0.8093 | 0.0722 | 11.2 |
| 이슈|ko-sroberta-multitask | kgn_adamic_adar_a0.3 | 18 | 0.9927 | 0.778 | 0.0698 | 11.15 |
| 이슈|ko-sroberta-multitask | kgn_overlap_a0.3 | 18 | 0.9511 | 0.8239 | 0.0739 | 11.14 |
| 이슈|ko-sroberta-multitask | kgn_adamic_adar_a1.0 | 18 | 0.9774 | 0.8082 | 0.0726 | 11.13 |
| 이슈|ko-sroberta-multitask | kgn_jaccard_a0.3 | 18 | 0.9744 | 0.7968 | 0.0718 | 11.1 |
| 이슈|ko-sroberta-multitask | kgn_jaccard_a0.1 | 18 | 0.9915 | 0.7754 | 0.0712 | 10.89 |
| 이슈|ko-sroberta-multitask | kgn_idf_cosine_a0.1 | 19 | 0.9897 | 0.7832 | 0.0719 | 10.89 |
| 이슈|ko-sroberta-multitask | kgn_adamic_adar_a0.5 | 19 | 0.988 | 0.7848 | 0.072 | 10.89 |
| 이슈|ko-sroberta-multitask | kgn_idf_cosine_a1.0 | 18 | 0.9148 | 0.8572 | 0.0794 | 10.8 |
| 이슈|ko-sroberta-multitask | kgn_jaccard_a0.7 | 17 | 0.9442 | 0.8145 | 0.076 | 10.72 |
| 이슈|ko-sroberta-multitask | kgn_overlap_a0.7 | 17 | 0.8925 | 0.8494 | 0.0793 | 10.71 |
| 이슈|ko-sroberta-multitask | kgn_overlap_a0.5 | 17 | 0.9207 | 0.8405 | 0.0788 | 10.67 |
| 이슈|ko-sroberta-multitask | kgn_adamic_adar_a0.7 | 17 | 0.9836 | 0.7931 | 0.0749 | 10.59 |
| 이슈|ko-sroberta-multitask | kgn_jaccard_a1.0 | 17 | 0.9227 | 0.8431 | 0.0797 | 10.58 |
| 이슈|ko-sroberta-multitask | kgn_adamic_adar_a0.1 | 17 | 0.9974 | 0.7931 | 0.0753 | 10.53 |
| 이슈|ko-sroberta-multitask | knn | 17 | 1.0 | 0.7895 | 0.0761 | 10.38 |
| 이슈|ko-sroberta-multitask | kgn_overlap_a0.1 | 17 | 0.9827 | 0.8108 | 0.0789 | 10.27 |
| 이슈|ko-sroberta-multitask | kgn_idf_cosine_a0.7 | 17 | 0.938 | 0.8244 | 0.0813 | 10.14 |
| 정기 시황|KURE-v1 | kgn_overlap_a1.0 | 23 | 0.464 | 0.6884 | 0.0574 | 11.99 |
| 정기 시황|KURE-v1 | kgn_idf_cosine_a1.0 | 23 | 0.6287 | 0.6763 | 0.0587 | 11.53 |
| 정기 시황|KURE-v1 | kgn_overlap_a0.7 | 22 | 0.6212 | 0.7057 | 0.0613 | 11.51 |
| 정기 시황|KURE-v1 | kgn_jaccard_a1.0 | 21 | 0.649 | 0.6968 | 0.0611 | 11.41 |
| 정기 시황|KURE-v1 | kgn_idf_cosine_a0.7 | 21 | 0.7193 | 0.688 | 0.065 | 10.58 |
| 정기 시황|KURE-v1 | snn | 26 | 0.6349 | 0.5588 | 0.0535 | 10.45 |
| 정기 시황|KURE-v1 | kgn_overlap_a0.5 | 21 | 0.7086 | 0.7439 | 0.0717 | 10.38 |
| 정기 시황|KURE-v1 | kgn_jaccard_a0.3 | 22 | 0.8777 | 0.6413 | 0.0632 | 10.15 |
| 정기 시황|KURE-v1 | kgn_idf_cosine_a0.3 | 19 | 0.8691 | 0.6931 | 0.0688 | 10.07 |
| 정기 시황|KURE-v1 | kgn_jaccard_a0.7 | 20 | 0.7369 | 0.7034 | 0.0703 | 10.01 |
| 정기 시황|KURE-v1 | kgn_idf_cosine_a0.5 | 19 | 0.789 | 0.6992 | 0.0706 | 9.91 |
| 정기 시황|KURE-v1 | kgn_jaccard_a0.5 | 21 | 0.8033 | 0.6437 | 0.0652 | 9.87 |
| 정기 시황|KURE-v1 | kgn_adamic_adar_a0.7 | 20 | 0.9499 | 0.6264 | 0.0645 | 9.72 |
| 정기 시황|KURE-v1 | kgn_overlap_a0.1 | 20 | 0.9385 | 0.6371 | 0.0677 | 9.41 |
| 정기 시황|KURE-v1 | kgn_overlap_a0.3 | 20 | 0.8181 | 0.701 | 0.0751 | 9.34 |
| 정기 시황|KURE-v1 | kgn_adamic_adar_a0.5 | 20 | 0.9642 | 0.6231 | 0.0685 | 9.09 |
| 정기 시황|KURE-v1 | kgn_adamic_adar_a0.3 | 20 | 0.978 | 0.6199 | 0.0683 | 9.08 |
| 정기 시황|KURE-v1 | kgn_adamic_adar_a1.0 | 19 | 0.9296 | 0.6325 | 0.0696 | 9.08 |
| 정기 시황|KURE-v1 | kgn_adamic_adar_a0.1 | 20 | 0.9925 | 0.6101 | 0.0673 | 9.07 |
| 정기 시황|KURE-v1 | kgn_idf_cosine_a0.1 | 19 | 0.9553 | 0.639 | 0.0717 | 8.91 |
| 정기 시황|KURE-v1 | kgn_jaccard_a0.1 | 18 | 0.9587 | 0.6353 | 0.0719 | 8.83 |
| 정기 시황|KURE-v1 | knn | 19 | 1.0 | 0.5961 | 0.0715 | 8.33 |
| 이슈|KURE-v1 | snn | 27 | 0.6498 | 0.853 | 0.053 | 16.11 |
| 이슈|KURE-v1 | kgn_jaccard_a0.7 | 22 | 0.947 | 0.9166 | 0.0616 | 14.89 |
| 이슈|KURE-v1 | kgn_overlap_a0.5 | 22 | 0.9244 | 0.9177 | 0.0629 | 14.6 |
| 이슈|KURE-v1 | kgn_idf_cosine_a0.5 | 22 | 0.957 | 0.9098 | 0.0628 | 14.48 |
| 이슈|KURE-v1 | kgn_jaccard_a1.0 | 22 | 0.9254 | 0.9151 | 0.0635 | 14.41 |
| 이슈|KURE-v1 | kgn_overlap_a1.0 | 21 | 0.8699 | 0.9078 | 0.0633 | 14.34 |
| 이슈|KURE-v1 | kgn_idf_cosine_a0.7 | 22 | 0.9408 | 0.9093 | 0.0637 | 14.27 |
| 이슈|KURE-v1 | kgn_adamic_adar_a0.5 | 20 | 0.9886 | 0.8999 | 0.0632 | 14.24 |
| 이슈|KURE-v1 | kgn_idf_cosine_a1.0 | 22 | 0.9201 | 0.9255 | 0.0653 | 14.16 |
| 이슈|KURE-v1 | kgn_adamic_adar_a1.0 | 21 | 0.978 | 0.914 | 0.0663 | 13.79 |
| 이슈|KURE-v1 | kgn_overlap_a0.7 | 20 | 0.901 | 0.9182 | 0.0672 | 13.67 |
| 이슈|KURE-v1 | kgn_overlap_a0.3 | 20 | 0.9535 | 0.9229 | 0.0686 | 13.46 |
| 이슈|KURE-v1 | kgn_jaccard_a0.5 | 20 | 0.9612 | 0.9218 | 0.0705 | 13.07 |
| 이슈|KURE-v1 | kgn_adamic_adar_a0.1 | 19 | 0.9975 | 0.9057 | 0.0694 | 13.06 |
| 이슈|KURE-v1 | kgn_idf_cosine_a0.3 | 20 | 0.9729 | 0.9125 | 0.0702 | 13.0 |
| 이슈|KURE-v1 | kgn_adamic_adar_a0.7 | 20 | 0.9841 | 0.9151 | 0.071 | 12.89 |
| 이슈|KURE-v1 | kgn_idf_cosine_a0.1 | 19 | 0.9905 | 0.9234 | 0.0723 | 12.77 |
| 이슈|KURE-v1 | kgn_jaccard_a0.3 | 19 | 0.9756 | 0.9151 | 0.0718 | 12.75 |
| 이슈|KURE-v1 | kgn_overlap_a0.1 | 20 | 0.983 | 0.9166 | 0.0721 | 12.72 |
| 이슈|KURE-v1 | kgn_jaccard_a0.1 | 19 | 0.9918 | 0.9208 | 0.0726 | 12.69 |
| 이슈|KURE-v1 | kgn_adamic_adar_a0.3 | 18 | 0.9934 | 0.9166 | 0.0724 | 12.66 |
| 이슈|KURE-v1 | knn | 19 | 1.0 | 0.9125 | 0.0754 | 12.11 |

## 보고서별 점수: 평균과 순위 일치

| 방법 | 평균 | ρ vs nugget V_strict | ρ vs 사람 |
|---|---|---|---|
| emb_match@0.6|KURE-v1 | 0.8489 | 0.509 |  |
| emb_match@0.6|ko-sroberta-multitask | 0.7482 | 0.522 |  |
| emb_match@0.7|KURE-v1 | 0.6382 | 0.603 |  |
| emb_match@0.7|ko-sroberta-multitask | 0.5548 | 0.619 |  |
| emb_match@0.8|KURE-v1 | 0.3888 | 0.597 |  |
| emb_match@0.8|ko-sroberta-multitask | 0.3427 | 0.639 |  |
| lexical_match | 0.355 | 0.545 |  |
| nugget_a | 0.4554 | 0.79 |  |
| nugget_cover | 0.5757 | 0.652 |  |
| nugget_v_strict | 0.4062 | 1.0 |  |
| topic_cov|kgn_adamic_adar_a0.1|KURE-v1 | 0.8461 | 0.24 |  |
| topic_cov|kgn_adamic_adar_a0.1|ko-sroberta-multitask | 0.8597 | 0.307 |  |
| topic_cov|kgn_adamic_adar_a0.3|KURE-v1 | 0.8432 | 0.261 |  |
| topic_cov|kgn_adamic_adar_a0.3|ko-sroberta-multitask | 0.8607 | 0.266 |  |
| topic_cov|kgn_adamic_adar_a0.5|KURE-v1 | 0.8178 | 0.232 |  |
| topic_cov|kgn_adamic_adar_a0.5|ko-sroberta-multitask | 0.8558 | 0.32 |  |
| topic_cov|kgn_adamic_adar_a0.7|KURE-v1 | 0.8396 | 0.272 |  |
| topic_cov|kgn_adamic_adar_a0.7|ko-sroberta-multitask | 0.8541 | 0.394 |  |
| topic_cov|kgn_adamic_adar_a1.0|KURE-v1 | 0.8337 | 0.303 |  |
| topic_cov|kgn_adamic_adar_a1.0|ko-sroberta-multitask | 0.862 | 0.344 |  |
| topic_cov|kgn_idf_cosine_a0.1|KURE-v1 | 0.8526 | 0.214 |  |
| topic_cov|kgn_idf_cosine_a0.1|ko-sroberta-multitask | 0.8677 | 0.279 |  |
| topic_cov|kgn_idf_cosine_a0.3|KURE-v1 | 0.8603 | 0.222 |  |
| topic_cov|kgn_idf_cosine_a0.3|ko-sroberta-multitask | 0.8623 | 0.338 |  |
| topic_cov|kgn_idf_cosine_a0.5|KURE-v1 | 0.8398 | 0.238 |  |
| topic_cov|kgn_idf_cosine_a0.5|ko-sroberta-multitask | 0.8458 | 0.316 |  |
| topic_cov|kgn_idf_cosine_a0.7|KURE-v1 | 0.8481 | 0.245 |  |
| topic_cov|kgn_idf_cosine_a0.7|ko-sroberta-multitask | 0.8454 | 0.338 |  |
| topic_cov|kgn_idf_cosine_a1.0|KURE-v1 | 0.8463 | 0.227 |  |
| topic_cov|kgn_idf_cosine_a1.0|ko-sroberta-multitask | 0.8285 | 0.398 |  |
| topic_cov|kgn_jaccard_a0.1|KURE-v1 | 0.8509 | 0.18 |  |
| topic_cov|kgn_jaccard_a0.1|ko-sroberta-multitask | 0.86 | 0.307 |  |
| topic_cov|kgn_jaccard_a0.3|KURE-v1 | 0.8555 | 0.294 |  |
| topic_cov|kgn_jaccard_a0.3|ko-sroberta-multitask | 0.8572 | 0.415 |  |
| topic_cov|kgn_jaccard_a0.5|KURE-v1 | 0.8511 | 0.275 |  |
| topic_cov|kgn_jaccard_a0.5|ko-sroberta-multitask | 0.8412 | 0.286 |  |
| topic_cov|kgn_jaccard_a0.7|KURE-v1 | 0.8505 | 0.244 |  |
| topic_cov|kgn_jaccard_a0.7|ko-sroberta-multitask | 0.8419 | 0.3 |  |
| topic_cov|kgn_jaccard_a1.0|KURE-v1 | 0.8331 | 0.243 |  |
| topic_cov|kgn_jaccard_a1.0|ko-sroberta-multitask | 0.8356 | 0.288 |  |
| topic_cov|kgn_overlap_a0.1|KURE-v1 | 0.8438 | 0.293 |  |
| topic_cov|kgn_overlap_a0.1|ko-sroberta-multitask | 0.8689 | 0.19 |  |
| topic_cov|kgn_overlap_a0.3|KURE-v1 | 0.8308 | 0.251 |  |
| topic_cov|kgn_overlap_a0.3|ko-sroberta-multitask | 0.8459 | 0.3 |  |
| topic_cov|kgn_overlap_a0.5|KURE-v1 | 0.8229 | 0.314 |  |
| topic_cov|kgn_overlap_a0.5|ko-sroberta-multitask | 0.8372 | 0.302 |  |
| topic_cov|kgn_overlap_a0.7|KURE-v1 | 0.8483 | 0.295 |  |
| topic_cov|kgn_overlap_a0.7|ko-sroberta-multitask | 0.8263 | 0.262 |  |
| topic_cov|kgn_overlap_a1.0|KURE-v1 | 0.8082 | 0.219 |  |
| topic_cov|kgn_overlap_a1.0|ko-sroberta-multitask | 0.7965 | 0.221 |  |
| topic_cov|knn|KURE-v1 | 0.8336 | 0.257 |  |
| topic_cov|knn|ko-sroberta-multitask | 0.8604 | 0.294 |  |
| topic_cov|snn|KURE-v1 | 0.81 | 0.22 |  |
| topic_cov|snn|ko-sroberta-multitask | 0.8126 | 0.322 |  |
| topic_js|kgn_adamic_adar_a0.1|KURE-v1 | 0.8053 | 0.3 |  |
| topic_js|kgn_adamic_adar_a0.1|ko-sroberta-multitask | 0.7939 | 0.262 |  |
| topic_js|kgn_adamic_adar_a0.3|KURE-v1 | 0.807 | 0.273 |  |
| topic_js|kgn_adamic_adar_a0.3|ko-sroberta-multitask | 0.8011 | 0.198 |  |
| topic_js|kgn_adamic_adar_a0.5|KURE-v1 | 0.8035 | 0.275 |  |
| topic_js|kgn_adamic_adar_a0.5|ko-sroberta-multitask | 0.7778 | 0.252 |  |
| topic_js|kgn_adamic_adar_a0.7|KURE-v1 | 0.8048 | 0.232 |  |
| topic_js|kgn_adamic_adar_a0.7|ko-sroberta-multitask | 0.7865 | 0.274 |  |
| topic_js|kgn_adamic_adar_a1.0|KURE-v1 | 0.8108 | 0.263 |  |
| topic_js|kgn_adamic_adar_a1.0|ko-sroberta-multitask | 0.8024 | 0.273 |  |
| topic_js|kgn_idf_cosine_a0.1|KURE-v1 | 0.8166 | 0.252 |  |
| topic_js|kgn_idf_cosine_a0.1|ko-sroberta-multitask | 0.7964 | 0.278 |  |
| topic_js|kgn_idf_cosine_a0.3|KURE-v1 | 0.8178 | 0.256 |  |
| topic_js|kgn_idf_cosine_a0.3|ko-sroberta-multitask | 0.8164 | 0.275 |  |
| topic_js|kgn_idf_cosine_a0.5|KURE-v1 | 0.8192 | 0.289 |  |
| topic_js|kgn_idf_cosine_a0.5|ko-sroberta-multitask | 0.8225 | 0.31 |  |
| topic_js|kgn_idf_cosine_a0.7|KURE-v1 | 0.8151 | 0.268 |  |
| topic_js|kgn_idf_cosine_a0.7|ko-sroberta-multitask | 0.8181 | 0.311 |  |
| topic_js|kgn_idf_cosine_a1.0|KURE-v1 | 0.8005 | 0.286 |  |
| topic_js|kgn_idf_cosine_a1.0|ko-sroberta-multitask | 0.7959 | 0.311 |  |
| topic_js|kgn_jaccard_a0.1|KURE-v1 | 0.8153 | 0.261 |  |
| topic_js|kgn_jaccard_a0.1|ko-sroberta-multitask | 0.789 | 0.231 |  |
| topic_js|kgn_jaccard_a0.3|KURE-v1 | 0.8027 | 0.266 |  |
| topic_js|kgn_jaccard_a0.3|ko-sroberta-multitask | 0.8082 | 0.286 |  |
| topic_js|kgn_jaccard_a0.5|KURE-v1 | 0.8049 | 0.275 |  |
| topic_js|kgn_jaccard_a0.5|ko-sroberta-multitask | 0.8072 | 0.317 |  |
| topic_js|kgn_jaccard_a0.7|KURE-v1 | 0.8257 | 0.311 |  |
| topic_js|kgn_jaccard_a0.7|ko-sroberta-multitask | 0.8075 | 0.342 |  |
| topic_js|kgn_jaccard_a1.0|KURE-v1 | 0.8084 | 0.292 |  |
| topic_js|kgn_jaccard_a1.0|ko-sroberta-multitask | 0.7981 | 0.303 |  |
| topic_js|kgn_overlap_a0.1|KURE-v1 | 0.8076 | 0.238 |  |
| topic_js|kgn_overlap_a0.1|ko-sroberta-multitask | 0.8043 | 0.231 |  |
| topic_js|kgn_overlap_a0.3|KURE-v1 | 0.8171 | 0.317 |  |
| topic_js|kgn_overlap_a0.3|ko-sroberta-multitask | 0.8123 | 0.305 |  |
| topic_js|kgn_overlap_a0.5|KURE-v1 | 0.8152 | 0.364 |  |
| topic_js|kgn_overlap_a0.5|ko-sroberta-multitask | 0.8158 | 0.295 |  |
| topic_js|kgn_overlap_a0.7|KURE-v1 | 0.8148 | 0.323 |  |
| topic_js|kgn_overlap_a0.7|ko-sroberta-multitask | 0.8057 | 0.341 |  |
| topic_js|kgn_overlap_a1.0|KURE-v1 | 0.7989 | 0.309 |  |
| topic_js|kgn_overlap_a1.0|ko-sroberta-multitask | 0.7994 | 0.363 |  |
| topic_js|knn|KURE-v1 | 0.8032 | 0.282 |  |
| topic_js|knn|ko-sroberta-multitask | 0.8113 | 0.262 |  |
| topic_js|snn|KURE-v1 | 0.7609 | 0.246 |  |
| topic_js|snn|ko-sroberta-multitask | 0.7369 | 0.306 |  |
| triple_recall | 0.3246 | 0.529 |  |
