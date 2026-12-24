import 'package:flutter/material.dart';

import '../../../../core/language/language_service.dart';
import '../../data/concept_api_service.dart';
import '../../../../shared/widgets/app_logo.dart';


class ConceptDetailPage extends StatefulWidget {

  final String conceptCode;


  const ConceptDetailPage({
    super.key,
    required this.conceptCode,
  });


  @override
  State<ConceptDetailPage> createState() =>
      _ConceptDetailPageState();

}



class _ConceptDetailPageState
    extends State<ConceptDetailPage> {




  final LanguageService languageService =
      LanguageService();



  Map<String,dynamic>? concept;

  Map<String,dynamic>? system;


  List<Map<String,dynamic>> items = [];
  final Map<String, String> _completionUpdates = {};
  bool _isSubmittingCompletionRound = false;


  String currentLanguage = 'fa';



  final Map<String,int> itemRewards = {


    "title_fa": 10,
    "title_en": 10,
    "title_ar": 10,


    "domain": 10,
    "category": 10,
    "canonical_meaning": 10,
    "definition": 10,
    "short_description": 10,


    "source": 10,
    "source_url": 10,
    "source_author": 10,
    "source_year": 10,
    "evidence": 10,


    "translation": 25,
    "question": 25,
    "mission": 35,

  };





  @override
  void initState(){

    super.initState();

    _initialize();

  }





  Future<void> _initialize() async {


    currentLanguage =
        await languageService.getLanguage();


    await languageService.load(
      currentLanguage,
    );


    await _loadConcept();



    if(mounted){

      setState((){});

    }


  }







  Future<void> _loadConcept() async {

    final result = await ConceptApiService().getConcept(
      conceptCode: widget.conceptCode,
    );

    final data = result["concept"];

    if (data == null) {
      if (!mounted) return;

      setState(() {
        concept = null;
        items = [];
        system = null;
      });

      return;
    }

    final conceptItems =
        Map<String, dynamic>.from(data["items"] ?? {});

    const requiredKeys = {
      "persian_title",
      "domain",
      "category",
      "canonical_meaning",
      "definition",
      "short_description",
      "source",
      "source_url",
      "source_author",
      "source_year",
      "evidence",
    };

    final mappedItems = conceptItems.entries.map((entry) {
      return <String, dynamic>{
        "item_key": entry.key,
        "item_value": entry.value,
        "is_required": requiredKeys.contains(entry.key) ? 1 : 0,
      };
    }).toList();

    if (!mounted) return;

    setState(() {
      concept = {
        "id": data["id"],
        "concept_code": data["concept_code"],
        "status": data["status"],
        "completeness": data["completeness"],
        "creator": data["creator"],
      };

      items = mappedItems;

      system = {
        "concept_code": data["concept_code"],
        "version": data["version"],
        "status": data["status"],
        "completeness": data["completeness"],
        "creator": data["creator"],
      };
    });
  }









  Future<void> _editCompletionItem(
      String itemKey, String currentValue) async {
    final controller = TextEditingController(text: currentValue);
    final value = await showDialog<String>(
      context: context,
      builder: (dialogContext) => AlertDialog(
        title: Text('ویرایش آیتم: $itemKey'),
        content: TextField(
          controller: controller,
          autofocus: true,
          minLines: 2,
          maxLines: 6,
          decoration: const InputDecoration(
            hintText: 'مقدار آیتم را وارد کنید',
            border: OutlineInputBorder(),
          ),
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(dialogContext),
            child: const Text('انصراف'),
          ),
          ElevatedButton(
            onPressed: () =>
                Navigator.pop(dialogContext, controller.text.trim()),
            child: const Text('ثبت تغییر'),
          ),
        ],
      ),
    );
    controller.dispose();

    if (value == null || value.trim().isEmpty || !mounted) return;
    setState(() => _completionUpdates[itemKey] = value.trim());
  }

  Future<void> _submitCompletionRound() async {
    if (_completionUpdates.isEmpty || _isSubmittingCompletionRound) return;

    final status =
        (concept?['status'] ?? system?['status'] ?? '').toString();
    if (status != 'PUBLISHED') {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(
          content: Text('ارسال نوبت فقط برای Concept منتشرشده مجاز است.'),
        ),
      );
      return;
    }

    setState(() => _isSubmittingCompletionRound = true);
    try {
      final result = await ConceptApiService().submitCompletionRound(
        conceptCode: widget.conceptCode,
        version: (system?['version'] ?? '1.0').toString(),
        items: Map<String, String>.from(_completionUpdates),
      );

      if (!mounted) return;
      setState(() => _completionUpdates.clear());
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: Text(
            'نوبت ثبت شد: ${result['round_id']} '
            '| درخواست تأیید: ${result['approval_id']}',
          ),
        ),
      );
      await _loadConcept();
    } on ConceptApiException catch (error) {
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text(error.message)),
      );
    } catch (_) {
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('خطای پیش‌بینی‌نشده هنگام ارسال نوبت.')),
      );
    } finally {
      if (mounted) {
        setState(() => _isSubmittingCompletionRound = false);
      }
    }
  }

  String _conceptName(){


    if(concept == null){

      return '';

    }



    switch(currentLanguage){


      case 'en':

        return (concept!['name_en'] ?? '')
            .toString();



      case 'ar':

        return (concept!['name_ar'] ?? '')
            .toString();



      default:

        return (concept!['name_fa'] ?? '')
            .toString();


    }


  }






  String _itemStatus(
      Map<String,dynamic> item,
      String key,
  ){


    final serverValue = item['item_value']?.toString().trim();
                    final value = _completionUpdates[key] ?? serverValue;



    if(value == null || value.isEmpty){

      return "EMPTY";

    }



    return "PENDING";


  }






  Color _itemColor(
      String status,
  ){


    switch(status){


      case "APPROVED":

        return Colors.green;



      case "PENDING":

        return Colors.orange;



      default:

        return Colors.grey;


    }


  }







  IconData _itemIcon(
      String status,
  ){


    switch(status){


      case "APPROVED":

        return Icons.check_circle;



      case "PENDING":

        return Icons.hourglass_empty;



      default:

        return Icons.edit;


    }


  }






  int calculateCompleteness(){


    final requiredItems =
    items.where(

      (item)=>
          item['is_required'] == 1,

    ).toList();



    if(requiredItems.isEmpty){

      return 0;

    }



    int completed = 0;



    for(final item in requiredItems){


      final value =
          item['item_value']
          ?.toString()
          .trim();



      if(value != null &&
          value.isNotEmpty){

        completed++;

      }


    }




    return
      ((completed /
          requiredItems.length)
          *
          100)
          .round();


  }
  int itemReward(
      String key,
  ){

    return itemRewards[key] ?? 0;

  }





  @override
  Widget build(
      BuildContext context,
  ){


    if(concept == null){

      return Scaffold(

        backgroundColor: Colors.black,

        body: const Center(

          child:
              CircularProgressIndicator(),

        ),

      );

    }



    final status =
        (concept!['status'] ?? 'PENDING')
            .toString();



    final completeness =
        calculateCompleteness();



    return Scaffold(

      backgroundColor:
          Colors.black,



      appBar:
          AppBar(

        backgroundColor:
            Colors.black,

        elevation:
            0,

        centerTitle:
            true,

        title:
            const SizedBox.shrink(),

      ),




      body:
          Stack(

        children:[


          const Positioned(

            top:18,

            left:0,

            right:0,

            child:
                Center(

              child:
                  AppLogo(

                type:
                    AppLogoType.dashboard,

              ),

            ),

          ),




          SingleChildScrollView(

            padding:
                const EdgeInsets.fromLTRB(
                  12,
                  180,
                  12,
                  20,
                ),


            child:
                Column(

              crossAxisAlignment:
                  CrossAxisAlignment.start,


              children:[




                Card(

                  color:
                      const Color(0xFF1B1B1B),


                  child:
                      ListTile(


                    leading:
                        Icon(

                      _statusIcon(status),

                      color:
                          _statusColor(status),

                    ),



                    title:
                        Text(

                      _conceptName(),

                      style:
                          TextStyle(

                        color:
                            _statusColor(status),

                        fontWeight:
                            FontWeight.bold,

                      ),

                    ),



                    subtitle:
                        Text(

                      "ID: ${widget.conceptCode}\n"
                      "STATUS: $status\n"
                      "COMPLETENESS: $completeness%",

                      style:
                          const TextStyle(

                        color:
                            Colors.grey,

                      ),

                    ),


                  ),

                ),




                const SizedBox(
                  height:12,
                ),




                _section(
                  "CONCEPT SYSTEM",
                  system,
                ),





                const SizedBox(
                  height:12,
                ),





                const Text(

                  "CONCEPT ITEMS",

                  style:
                      TextStyle(

                    color:
                        Colors.white,

                    fontSize:
                        18,

                    fontWeight:
                        FontWeight.bold,

                  ),

                ),





                const SizedBox(
                  height:8,
                ),





                ...items.map(

                  (item){


                    final key =
                        item['item_key']
                        .toString();



                    final value =
                        item['item_value']
                        ?.toString()
                        .trim();



                    final completed =
                        value != null &&
                        value.isNotEmpty;



                    final reward =
                        itemReward(key);



                    final itemStatus =
                        _itemStatus(item, key);



                    return Card(

                      color:
                          const Color(0xFF1B1B1B),



                      child:
                          ListTile(



                        onTap: !completed
                            ? () => _editCompletionItem(key, value ?? '')
                            : null,




                        title:
                            Text(

                          key,

                          style:
                              const TextStyle(

                            color:
                                Colors.amber,

                            fontWeight:
                                FontWeight.w600,

                          ),

                        ),




                        subtitle:
                            Column(

                          crossAxisAlignment:
                              CrossAxisAlignment.start,


                          children:[


                            Text(

                              completed
                              ? value
                              : "NEED COMPLETION",

                              style:
                                  const TextStyle(

                                color:
                                    Colors.grey,

                              ),

                            ),




                            const SizedBox(
                              height:4,
                            ),




                            Text(

                              "REWARD: +$reward",

                              style:
                                  const TextStyle(

                                color:
                                    Colors.amber,

                                fontSize:
                                    12,

                              ),

                            ),


                          ],

                        ),





                        trailing:
                            Icon(

                          _itemIcon(
                            itemStatus,
                          ),

                          color:
                              _itemColor(
                                itemStatus,
                              ),

                        ),



                      ),

                    );


                  },


                ),



                if (_completionUpdates.isNotEmpty) ...[
                  const SizedBox(height: 12),
                  SizedBox(
                    width: double.infinity,
                    child: ElevatedButton.icon(
                      onPressed: _isSubmittingCompletionRound
                          ? null
                          : _submitCompletionRound,
                      icon: _isSubmittingCompletionRound
                          ? const SizedBox(
                              width: 18,
                              height: 18,
                              child: CircularProgressIndicator(strokeWidth: 2),
                            )
                          : const Icon(Icons.send),
                      label: Text(
                        _isSubmittingCompletionRound
                            ? 'در حال ارسال...'
                            : 'ارسال نوبت تکمیل (${_completionUpdates.length} آیتم)',
                      ),
                    ),
                  ),
                ],

              ],

            ),


          ),


        ],


      ),


    );

  }







  Color _statusColor(
      String status,
  ){


    switch(status){


      case 'APPROVED':

        return Colors.amber;



      case 'REJECTED':

        return Colors.red;



      case 'PENDING':

        return Colors.orange;



      default:

        return Colors.grey;


    }


  }







  IconData _statusIcon(
      String status,
  ){


    switch(status){


      case 'APPROVED':

        return Icons.verified;



      case 'REJECTED':

        return Icons.cancel;



      default:

        return Icons.schedule;


    }


  }







  Widget _section(
      String title,
      Map<String,dynamic>? data,
  ){


    return Card(

      color:
          const Color(0xFF1B1B1B),


      child:
          Padding(

        padding:
            const EdgeInsets.all(12),


        child:
            Column(

          crossAxisAlignment:
              CrossAxisAlignment.start,


          children:[


            Text(

              title,

              style:
                  const TextStyle(

                color:
                    Colors.white,

                fontSize:
                    18,

                fontWeight:
                    FontWeight.bold,

              ),

            ),




            const SizedBox(
              height:8,
            ),




            Text(

              data?.toString()
              ??
              "NO DATA",

              style:
                  const TextStyle(

                color:
                    Colors.grey,

              ),

            ),


          ],


        ),

      ),

    );


  }

}
